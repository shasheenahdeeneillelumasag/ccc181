from flask import Blueprint, current_app, request, url_for
from sqlalchemy import func
from werkzeug.exceptions import HTTPException

from models import Barangay, Family, Ticket, db
from datetime import time
from queries import call_next, queue_position

api = Blueprint("api", __name__, url_prefix="/api/v1")

STATUSES = {"waiting", "called", "received", "no-show", "left"}

NEXT = {
    "waiting": {"called", "left", "no-show"},
    "called": {"received", "no-show", "left", "waiting"},
}

def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # A wrong URL or method never reaches the blueprint, so catch it app-wide
    # and answer in JSON only for API paths. Other pages keep Flask's HTML page.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def barangay_json(b):
    return {
        "id": b.id,
        "name": b.name,
        "slot_time": b.slot_time.strftime("%H:%M"),
        "active": b.active,
    }


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "status": t.status,
        "family_id": t.family_id,
        "head_name": t.family.head_name,
        "household_size": t.family.household_size,
        "barangay_id": t.family.barangay_id,
        "barangay": t.family.barangay.name,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
    }


@api.get("/barangays")
def list_barangays():
    stmt = db.select(Barangay).filter_by(active=True).order_by(Barangay.slot_time, Barangay.name)
    return [barangay_json(b) for b in db.session.scalars(stmt)]


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")

    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)

    base = db.select(Ticket).join(Family).filter(Ticket.status == status)
    barangay_id = request.args.get("barangay_id", type=int)
    if barangay_id:
        base = base.filter(Family.barangay_id == barangay_id)

    total = db.session.scalar(db.select(func.count()).select_from(base.subquery()))
    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id).limit(limit).offset(offset)
    ).all()

    return {
        "items": [ticket_json(t) for t in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))

def validate_ticket(data):
    errors = {}
    head_name = data.get("head_name")
    if not isinstance(head_name, str) or not head_name.strip() or len(head_name.strip()) > 100:
        errors["head_name"] = "Required, up to 100 characters."

    household_size = data.get("household_size")
    if isinstance(household_size, bool) or not isinstance(household_size, int) or household_size < 1:
        errors["household_size"] = "Required integer of at least 1."

    bid = data.get("barangay_id")
    if isinstance(bid, bool) or not isinstance(bid, int):
        errors["barangay_id"] = "Required integer."
    else:
        b = db.session.get(Barangay, bid)
        if b is None or not b.active:
            errors["barangay_id"] = "No such active barangay."
    return errors


@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)

    clean_name = " ".join(data["head_name"].split()).title()
    bid = data["barangay_id"]

    family = db.session.scalar(
        db.select(Family).filter(
            Family.barangay_id == bid,
            func.lower(Family.head_name) == clean_name.lower(),
        )
    )
    if family is None:
        family = Family(
            head_name=clean_name,
            household_size=data["household_size"],
            barangay_id=bid,
        )
        db.session.add(family)
        db.session.flush()
    else:
        existing = db.session.scalar(
            db.select(Ticket).filter(
                Ticket.family_id == family.id,
                Ticket.status.in_(["waiting", "called", "received"]),
            )
        )
        if existing is not None:
            if existing.status == "received":
                return problem(409, "This family has already received relief goods.")
            return problem(409, "This family already has an open ticket in the queue.")
        family.household_size = data["household_size"]

    t = Ticket(family=family)
    db.session.add(t)
    db.session.commit()
    return ticket_json(t), 201, {"Location": url_for("api.get_ticket", ticket_id=t.id)}


@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})
    new = data["status"]
    if new not in STATUSES:
        return problem(422, "Invalid change.", {"status": f"Must be one of {sorted(STATUSES)}."})
    if new not in NEXT.get(t.status, set()):
        return problem(409, f"Cannot go from {t.status} to {new}.")

    if new == "received":
        already_received = db.session.scalar(
            db.select(Ticket).filter(
                Ticket.family_id == t.family_id,
                Ticket.status == "received",
                Ticket.id != t.id,
            )
        )
        if already_received is not None:
            return problem(409, "This family has already received relief goods.")

    t.status = new
    if new == "called":
        t.called_at = func.now()
    db.session.commit()
    return ticket_json(t)


@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    if t.status == "received":
        return problem(409, "A received ticket cannot be deleted.")
    db.session.delete(t)
    db.session.commit()
    return "", 204


@api.post("/barangays/<int:barangay_id>/call-next")
def api_call_next(barangay_id):
    db.get_or_404(Barangay, barangay_id)
    t = call_next(barangay_id)
    if t is None:
        return problem(409, "No one is waiting for this barangay.")
    return ticket_json(t)


@api.patch("/barangays/<int:barangay_id>")
def update_barangay(barangay_id):
    b = db.get_or_404(Barangay, barangay_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return problem(400, "Body must be a non-empty JSON object.")

    errors = {}
    if "name" in data:
        name = data["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
            errors["name"] = "Required, up to 60 characters."
        else:
            dup = db.session.scalar(
                db.select(Barangay).filter(
                    func.lower(Barangay.name) == name.strip().lower(),
                    Barangay.id != b.id,
                )
            )
            if dup is not None:
                errors["name"] = "A barangay with that name already exists."

    if "slot_time" in data:
        raw_time = data["slot_time"]
        if not isinstance(raw_time, str):
            errors["slot_time"] = "Must be HH:MM (24-hour format)."
        else:
            try:
                parsed_time = time.fromisoformat(raw_time.strip())
            except ValueError:
                errors["slot_time"] = "Must be HH:MM (24-hour format)."

    if "active" in data and not isinstance(data["active"], bool):
        errors["active"] = "Must be true or false."

    if errors:
        return problem(422, "Invalid barangay.", errors)

    if "name" in data:
        b.name = data["name"].strip()
    if "slot_time" in data:
        b.slot_time = parsed_time
    if "active" in data:
        b.active = data["active"]

    db.session.commit()
    return barangay_json(b)