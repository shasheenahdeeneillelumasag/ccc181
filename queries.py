"""SQL queries for the queue, written with text() and named parameters."""
from sqlalchemy import text

from models import db

WAITING_LIST = text("""
    SELECT t.id,
           f.head_name      AS person,
           f.household_size AS household_size,
           b.name           AS service,
           b.slot_time      AS slot_time,
           t.status,
           t.created_at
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