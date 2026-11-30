"""SQL queries for the queue, written with text() and named parameters."""
from sqlalchemy import text

from models import db, Family, Ticket

WAITING_LIST = text("""
    SELECT t.id,
           f.head_name      AS person,
           f.household_size AS household_size,
           b.name           AS service,
           b.slot_time      AS slot_time,
           t.status,
           t.created_at,
           t.created_at < now() - (
               SELECT AVG(called_at - created_at)
               FROM tickets
               WHERE called_at IS NOT NULL
           ) AS waiting_long
    FROM tickets t
    JOIN families f  ON f.id = t.family_id
    JOIN barangays b ON b.id = f.barangay_id
    WHERE t.status IN ('waiting', 'called')
      AND (CAST(:service_id AS integer) IS NULL OR f.barangay_id = :service_id)
    ORDER BY t.created_at, t.id
""")


def waiting_list(service_id=None):
    return db.session.execute(WAITING_LIST, {"service_id": service_id}).mappings().all()


POSITION = text("""
    WITH line AS (
        SELECT t.id,
               ROW_NUMBER() OVER (PARTITION BY f.barangay_id ORDER BY t.created_at, t.id) AS position,
               COUNT(*)     OVER (PARTITION BY f.barangay_id)                            AS in_line
        FROM tickets t
        JOIN families f ON f.id = t.family_id
        WHERE t.status = 'waiting'
    )
    SELECT position, in_line FROM line WHERE id = :ticket_id
""")


def queue_position(ticket_id):
    """Return (position, in_line) for a waiting ticket, or (None, None) if it is not waiting."""
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    return (row.position, row.in_line) if row else (None, None)


DAILY_SUMMARY = text("""
    WITH daily AS (
        SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
               COUNT(*)                                     AS joined,
               COUNT(*) FILTER (WHERE status = 'received')  AS received,
               COUNT(*) FILTER (WHERE status = 'no-show')   AS no_show,
               COUNT(*) FILTER (WHERE status = 'left')      AS left_queue
        FROM tickets
        GROUP BY 1
    )
    SELECT day, joined, received, no_show, left_queue,
           ROUND(100.0 * received / joined, 1) AS received_pct
    FROM daily
    ORDER BY day DESC
    LIMIT 7
""")


def daily_summary():
    return db.session.execute(DAILY_SUMMARY).mappings().all()


SERVICES_TODAY = text("""
    SELECT b.name,
           COUNT(t.id) AS tickets,
           AVG(t.called_at - t.created_at) AS avg_wait
    FROM barangays b
    LEFT JOIN families f ON f.barangay_id = b.id
    LEFT JOIN tickets t
           ON t.family_id = f.id
          AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
              = (now() AT TIME ZONE 'Asia/Manila')::date
    GROUP BY b.name
    ORDER BY tickets DESC, b.name
""")


def services_today():
    return db.session.execute(SERVICES_TODAY).mappings().all()


BARANGAY_DAILY_REPORT = text("""
    WITH by_barangay_day AS (
        SELECT (t.created_at AT TIME ZONE 'Asia/Manila')::date AS day,
               b.name                                          AS barangay,
               COUNT(*)                                        AS joined,
               COUNT(*) FILTER (WHERE t.status = 'received')   AS received,
               COUNT(*) FILTER (WHERE t.status = 'no-show')    AS no_show,
               COUNT(*) FILTER (WHERE t.status = 'left')       AS left_queue
        FROM tickets t
        JOIN families f  ON f.id = t.family_id
        JOIN barangays b ON b.id = f.barangay_id
        GROUP BY 1, b.name
    )
    SELECT day, barangay, joined, received, no_show, left_queue,
           ROUND(100.0 * received / joined, 1) AS received_pct
    FROM by_barangay_day
    ORDER BY day DESC, barangay
    LIMIT 21
""")


def barangay_daily_report():
    return db.session.execute(BARANGAY_DAILY_REPORT).mappings().all()


def call_next(barangay_id):
    """Call the oldest waiting ticket for a barangay. Two staff can never get the same one."""
    stmt = (
        db.select(Ticket)
        .join(Family, Family.id == Ticket.family_id)
        .where(Family.barangay_id == barangay_id, Ticket.status == "waiting")
        .order_by(Ticket.created_at, Ticket.id)
        .limit(1)
        .with_for_update(of=Ticket, skip_locked=True)
    )
    t = db.session.scalars(stmt).first()
    if t is None:
        return None
    t.status = "called"
    t.called_at = db.func.now()
    db.session.commit()
    return t