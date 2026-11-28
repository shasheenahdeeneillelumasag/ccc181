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