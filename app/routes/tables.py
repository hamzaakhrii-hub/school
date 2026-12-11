"""Dining tables and floor status."""
from flask import Blueprint, g

from .. import db
from ..security import MANAGEMENT, STAFF, ApiError, audit, auth_required, body, validate

bp = Blueprint("tables", __name__)

TABLE_STATUSES = ["available", "occupied", "reserved", "cleaning"]
SCHEMA = {
    "number": {"type": int, "required": True, "min": 1, "max": 999},
    "capacity": {"type": int, "required": True, "min": 1, "max": 30},
    "location": {"type": str, "maxlen": 40, "default": "Main Hall"},
    "status": {"type": str, "choices": TABLE_STATUSES, "default": "available"},
}


@bp.get("/tables")
@auth_required(*STAFF)
def list_tables():
    items = db.rows(
        """SELECT t.*,
                  (SELECT o.id FROM orders o WHERE o.table_id = t.id
                     AND o.status NOT IN ('completed','cancelled') ORDER BY o.id DESC LIMIT 1) AS active_order_id,
                  (SELECT o.total FROM orders o WHERE o.table_id = t.id
                     AND o.status NOT IN ('completed','cancelled') ORDER BY o.id DESC LIMIT 1) AS active_order_total
           FROM dining_tables t ORDER BY t.number""")
    return {"items": items}


@bp.post("/tables")
@auth_required(*MANAGEMENT)
def create_table():
    data = validate(body(), SCHEMA)
    if db.scalar("SELECT 1 FROM dining_tables WHERE number = ?", (data["number"],)):
        raise ApiError(409, "This table number already exists", {"number": "Already exists"})
    tid = db.execute("INSERT INTO dining_tables (number, capacity, location, status) VALUES (?,?,?,?)",
                     (data["number"], data["capacity"], data["location"], data["status"]))
    audit("create", "table", tid)
    db.commit()
    return db.row("SELECT * FROM dining_tables WHERE id = ?", (tid,)), 201


@bp.patch("/tables/<int:tid>")
@auth_required(*STAFF)
def update_table(tid):
    if not db.scalar("SELECT 1 FROM dining_tables WHERE id = ?", (tid,)):
        raise ApiError(404, "Table not found")
    data = validate(body(), SCHEMA, partial=True)
    if g.user["role"] not in MANAGEMENT and set(data) - {"status"}:
        raise ApiError(403, "Only managers can edit table details")
    if "number" in data and db.scalar("SELECT 1 FROM dining_tables WHERE number = ? AND id != ?",
                                      (data["number"], tid)):
        raise ApiError(409, "This table number already exists", {"number": "Already exists"})
    if data.get("status") == "available" and db.scalar(
            "SELECT 1 FROM orders WHERE table_id = ? AND status NOT IN ('completed','cancelled')", (tid,)):
        raise ApiError(409, "This table still has an open order")
    if not data:
        raise ApiError(400, "Nothing to update")
    db.execute(f"UPDATE dining_tables SET {', '.join(f'{k} = ?' for k in data)} WHERE id = ?", (*data.values(), tid))
    audit("update", "table", tid, data)
    db.commit()
    return db.row("SELECT * FROM dining_tables WHERE id = ?", (tid,))


@bp.delete("/tables/<int:tid>")
@auth_required(*MANAGEMENT)
def delete_table(tid):
    if not db.scalar("SELECT 1 FROM dining_tables WHERE id = ?", (tid,)):
        raise ApiError(404, "Table not found")
    if db.scalar("SELECT 1 FROM orders WHERE table_id = ? AND status NOT IN ('completed','cancelled')", (tid,)):
        raise ApiError(409, "This table has an open order")
    db.execute("DELETE FROM dining_tables WHERE id = ?", (tid,))
    audit("delete", "table", tid)
    db.commit()
    return {"message": "Table deleted"}
