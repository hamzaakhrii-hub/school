"""Table reservations with availability and conflict checks."""
from datetime import datetime, timedelta

from flask import Blueprint, g, request

from .. import db
from ..security import (PHONE_RE, STAFF, ApiError, audit, auth_required, body, page_args,
                        parse_iso, validate)

bp = Blueprint("reservations", __name__)

STATUSES = ["pending", "confirmed", "seated", "completed", "cancelled", "no_show"]
TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"seated", "cancelled", "no_show"},
    "seated": {"completed"},
    "completed": set(), "cancelled": set(), "no_show": set(),
}
ACTIVE = ("pending", "confirmed", "seated")
FMT = "%Y-%m-%d %H:%M"


def _get(rid):
    res = db.row("""SELECT r.*, t.number AS table_number FROM reservations r
                    LEFT JOIN dining_tables t ON t.id = r.table_id WHERE r.id = ?""", (rid,))
    if not res:
        raise ApiError(404, "Reservation not found")
    if g.user["role"] == "customer" and res["customer_id"] != g.user["id"]:
        raise ApiError(404, "Reservation not found")
    return res


def _check_hours(when):
    open_h = int(db.get_setting("open_hour", "12"))
    close_h = int(db.get_setting("close_hour", "23"))
    if not (open_h <= when.hour < close_h):
        raise ApiError(422, "Please correct the highlighted fields",
                       {"reserved_for": f"We accept bookings between {open_h}:00 and {close_h}:00"})


def table_conflict(table_id, when, duration, exclude_id=None):
    start, end = when, when + timedelta(minutes=duration)
    for r in db.rows("SELECT id, reserved_for, duration_minutes FROM reservations "
                     "WHERE table_id = ? AND status IN ('pending','confirmed','seated') AND id != ?",
                     (table_id, exclude_id or 0)):
        o_start = datetime.strptime(r["reserved_for"], FMT)
        o_end = o_start + timedelta(minutes=r["duration_minutes"])
        if start < o_end and o_start < end:
            return True
    return False


def find_table(party_size, when, duration, exclude_id=None):
    """Best fit: the smallest free table that seats the party."""
    for t in db.rows("SELECT id, capacity FROM dining_tables WHERE capacity >= ? ORDER BY capacity, number",
                     (party_size,)):
        if not table_conflict(t["id"], when, duration, exclude_id):
            return t["id"]
    return None


@bp.get("/reservations")
@auth_required()
def list_reservations():
    page, per_page = page_args(50)
    sql = """SELECT r.*, t.number AS table_number FROM reservations r
             LEFT JOIN dining_tables t ON t.id = r.table_id WHERE 1=1"""
    args = []
    if g.user["role"] == "customer":
        sql += " AND r.customer_id = ?"
        args.append(g.user["id"])
    if (status := request.args.get("status")) in STATUSES:
        sql += " AND r.status = ?"
        args.append(status)
    if date := request.args.get("date"):
        parse_iso(date, "date")
        sql += " AND date(r.reserved_for) = date(?)"
        args.append(date)
    if request.args.get("upcoming") == "1":
        sql += " AND r.reserved_for >= ? AND r.status IN ('pending','confirmed','seated')"
        args.append(datetime.now().strftime("%Y-%m-%d 00:00"))
        sql += " ORDER BY r.reserved_for ASC"
    else:
        sql += " ORDER BY r.reserved_for DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": items, "total": total, "page": page, "per_page": per_page}


@bp.get("/reservations/availability")
@auth_required()
def availability():
    when = parse_iso(request.args.get("when", ""), "when")
    try:
        party = int(request.args.get("party_size", "2"))
    except ValueError:
        raise ApiError(400, "party_size must be an integer")
    table_id = find_table(party, when, 90)
    return {"available": table_id is not None}


@bp.post("/reservations")
@auth_required()
def create_reservation():
    is_customer = g.user["role"] == "customer"
    data = validate(body(), {
        "customer_name": {"type": str, "required": not is_customer, "minlen": 2, "maxlen": 80},
        "phone": {"type": str, "required": not is_customer, "maxlen": 20, "pattern": PHONE_RE,
                  "pattern_msg": "Enter a valid phone number"},
        "party_size": {"type": int, "required": True, "min": 1, "max": 30},
        "reserved_for": {"type": str, "required": True, "maxlen": 30},
        "duration_minutes": {"type": int, "min": 30, "max": 240, "default": 90},
        "table_id": {"type": int, "min": 1},
        "notes": {"type": str, "maxlen": 300},
    })
    when = parse_iso(data["reserved_for"], "reserved_for").replace(second=0, microsecond=0)
    if when < datetime.now():
        raise ApiError(422, "Please correct the highlighted fields", {"reserved_for": "Choose a future time"})
    if when > datetime.now() + timedelta(days=60):
        raise ApiError(422, "Please correct the highlighted fields",
                       {"reserved_for": "Bookings open up to 60 days ahead"})
    _check_hours(when)
    if is_customer:
        data["customer_name"] = data.get("customer_name") or g.user["name"]
        data["phone"] = data.get("phone") or g.user["phone"]
        if not data["phone"]:
            raise ApiError(422, "Please correct the highlighted fields", {"phone": "This field is required"})
        data.pop("table_id", None)  # customers cannot pick tables directly
    table_id = data.get("table_id")
    if table_id:
        table = db.row("SELECT * FROM dining_tables WHERE id = ?", (table_id,))
        if not table:
            raise ApiError(422, "Please correct the highlighted fields", {"table_id": "Unknown table"})
        if table["capacity"] < data["party_size"]:
            raise ApiError(409, f"Table {table['number']} seats only {table['capacity']}")
        if table_conflict(table_id, when, data["duration_minutes"]):
            raise ApiError(409, f"Table {table['number']} is already booked at that time")
    else:
        table_id = find_table(data["party_size"], when, data["duration_minutes"])
        if table_id is None:
            raise ApiError(409, "No table is free for that party size and time. Please try another slot.")
    status = "pending" if is_customer else "confirmed"
    rid = db.execute(
        """INSERT INTO reservations (customer_id, customer_name, phone, party_size, table_id, reserved_for,
                                     duration_minutes, status, notes) VALUES (?,?,?,?,?,?,?,?,?)""",
        (g.user["id"] if is_customer else None, data["customer_name"], data["phone"], data["party_size"],
         table_id, when.strftime(FMT), data["duration_minutes"], status, data.get("notes")))
    audit("create", "reservation", rid)
    db.commit()
    return _get(rid), 201


@bp.patch("/reservations/<int:rid>")
@auth_required()
def update_reservation(rid):
    res = _get(rid)
    data = validate(body(), {
        "status": {"type": str, "choices": STATUSES},
        "table_id": {"type": int, "min": 1},
        "notes": {"type": str, "maxlen": 300},
    }, partial=True)
    if g.user["role"] == "customer":
        if set(data) != {"status"} or data["status"] != "cancelled":
            raise ApiError(403, "Customers can only cancel their reservations")
    elif g.user["role"] not in STAFF:
        raise ApiError(403, "Not allowed")
    if "status" in data and data["status"] != res["status"]:
        if data["status"] not in TRANSITIONS[res["status"]]:
            raise ApiError(409, f"Cannot change a {res['status']} reservation to {data['status']}")
    if "table_id" in data:
        table = db.row("SELECT * FROM dining_tables WHERE id = ?", (data["table_id"],))
        if not table:
            raise ApiError(422, "Please correct the highlighted fields", {"table_id": "Unknown table"})
        if table["capacity"] < res["party_size"]:
            raise ApiError(409, f"Table {table['number']} seats only {table['capacity']}")
        if table_conflict(table["id"], datetime.strptime(res["reserved_for"], FMT), res["duration_minutes"], rid):
            raise ApiError(409, f"Table {table['number']} is already booked at that time")
    if not data:
        raise ApiError(400, "Nothing to update")
    db.execute(f"UPDATE reservations SET {', '.join(f'{k} = ?' for k in data)} WHERE id = ?", (*data.values(), rid))
    table_id = data.get("table_id", res["table_id"])
    if data.get("status") == "seated" and table_id:
        db.execute("UPDATE dining_tables SET status = 'occupied' WHERE id = ?", (table_id,))
    audit("update", "reservation", rid, data)
    db.commit()
    return _get(rid)
