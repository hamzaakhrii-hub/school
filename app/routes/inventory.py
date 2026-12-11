"""Ingredient inventory, stock movements and low-stock alerts."""
from flask import Blueprint, g, request

from .. import db
from ..security import MANAGEMENT, ApiError, audit, auth_required, body, page_args, validate

bp = Blueprint("inventory", __name__)

ING_SCHEMA = {
    "name": {"type": str, "required": True, "minlen": 2, "maxlen": 60},
    "unit": {"type": str, "required": True, "choices": ["kg", "g", "l", "ml", "pcs", "dozen", "pack"]},
    "stock_qty": {"type": float, "min": 0, "max": 1_000_000, "default": 0},
    "reorder_level": {"type": float, "min": 0, "max": 1_000_000, "default": 0},
    "unit_cost": {"type": float, "min": 0, "max": 1_000_000, "default": 0},
    "supplier": {"type": str, "maxlen": 100},
}


def _ingredient(iid):
    ing = db.row("SELECT *, stock_qty <= reorder_level AS is_low FROM ingredients WHERE id = ?", (iid,))
    if not ing:
        raise ApiError(404, "Ingredient not found")
    return ing


@bp.get("/inventory")
@auth_required(*MANAGEMENT, "chef")
def list_ingredients():
    sql = "SELECT *, stock_qty <= reorder_level AS is_low, ROUND(stock_qty * unit_cost, 2) AS stock_value FROM ingredients WHERE 1=1"
    args = []
    if q := request.args.get("q", "").strip():
        sql += " AND name LIKE ?"
        args.append(f"%{q}%")
    if request.args.get("low") == "1":
        sql += " AND stock_qty <= reorder_level"
    sql += " ORDER BY (stock_qty <= reorder_level) DESC, name"
    items = db.rows(sql, args)
    return {"items": items,
            "summary": {"count": len(items),
                        "low_stock": sum(1 for i in items if i["is_low"]),
                        "stock_value": round(sum(i["stock_value"] for i in items), 2)}}


@bp.post("/inventory")
@auth_required(*MANAGEMENT)
def create_ingredient():
    data = validate(body(), ING_SCHEMA)
    if db.scalar("SELECT 1 FROM ingredients WHERE name = ?", (data["name"],)):
        raise ApiError(409, "An ingredient with this name already exists", {"name": "Already exists"})
    iid = db.execute(
        "INSERT INTO ingredients (name, unit, stock_qty, reorder_level, unit_cost, supplier) VALUES (?,?,?,?,?,?)",
        (data["name"], data["unit"], data["stock_qty"], data["reorder_level"], data["unit_cost"], data.get("supplier")))
    if data["stock_qty"]:
        db.execute("INSERT INTO stock_movements (ingredient_id, change_qty, reason, reference, user_id) "
                   "VALUES (?,?, 'purchase', 'Opening stock', ?)", (iid, data["stock_qty"], g.user["id"]))
    audit("create", "ingredient", iid)
    db.commit()
    return _ingredient(iid), 201


@bp.patch("/inventory/<int:iid>")
@auth_required(*MANAGEMENT)
def update_ingredient(iid):
    _ingredient(iid)
    schema = {k: v for k, v in ING_SCHEMA.items() if k != "stock_qty"}  # stock changes go through /adjust
    data = validate(body(), schema, partial=True)
    if "name" in data and db.scalar("SELECT 1 FROM ingredients WHERE name = ? AND id != ?", (data["name"], iid)):
        raise ApiError(409, "An ingredient with this name already exists", {"name": "Already exists"})
    if not data:
        raise ApiError(400, "Nothing to update (use stock adjustment to change quantity)")
    db.execute(f"UPDATE ingredients SET {', '.join(f'{k} = ?' for k in data)}, updated_at = datetime('now','localtime') "
               f"WHERE id = ?", (*data.values(), iid))
    audit("update", "ingredient", iid, data)
    db.commit()
    return _ingredient(iid)


@bp.delete("/inventory/<int:iid>")
@auth_required(*MANAGEMENT)
def delete_ingredient(iid):
    _ingredient(iid)
    used = db.rows("""SELECT m.name FROM recipe_items r JOIN menu_items m ON m.id = r.menu_item_id
                      WHERE r.ingredient_id = ? AND m.is_deleted = 0""", (iid,))
    if used:
        raise ApiError(409, "This ingredient is used in recipes: " + ", ".join(u["name"] for u in used[:5]))
    db.execute("DELETE FROM recipe_items WHERE ingredient_id = ?", (iid,))
    db.execute("DELETE FROM ingredients WHERE id = ?", (iid,))
    audit("delete", "ingredient", iid)
    db.commit()
    return {"message": "Ingredient deleted"}


@bp.post("/inventory/<int:iid>/adjust")
@auth_required(*MANAGEMENT, "chef")
def adjust_stock(iid):
    ing = _ingredient(iid)
    data = validate(body(), {
        "change_qty": {"type": float, "required": True, "min": -1_000_000, "max": 1_000_000},
        "reason": {"type": str, "required": True, "choices": ["purchase", "waste", "adjustment"]},
        "reference": {"type": str, "maxlen": 200},
    })
    if data["change_qty"] == 0:
        raise ApiError(422, "Please correct the highlighted fields", {"change_qty": "Cannot be zero"})
    if data["reason"] == "purchase" and data["change_qty"] < 0:
        raise ApiError(422, "Please correct the highlighted fields", {"change_qty": "A purchase must add stock"})
    if data["reason"] == "waste" and data["change_qty"] > 0:
        data["change_qty"] = -data["change_qty"]
    if g.user["role"] == "chef" and data["reason"] == "purchase":
        raise ApiError(403, "Only managers can record purchases")
    new_qty = ing["stock_qty"] + data["change_qty"]
    if new_qty < 0:
        raise ApiError(409, f"Stock cannot go below zero (current: {ing['stock_qty']} {ing['unit']})")
    db.execute("UPDATE ingredients SET stock_qty = ?, updated_at = datetime('now','localtime') WHERE id = ?",
               (round(new_qty, 3), iid))
    db.execute("INSERT INTO stock_movements (ingredient_id, change_qty, reason, reference, user_id) VALUES (?,?,?,?,?)",
               (iid, data["change_qty"], data["reason"], data.get("reference"), g.user["id"]))
    audit("adjust_stock", "ingredient", iid, data)
    db.commit()
    return _ingredient(iid)


@bp.get("/inventory/movements")
@auth_required(*MANAGEMENT, "chef")
def list_movements():
    page, per_page = page_args(30)
    sql = """SELECT s.*, i.name AS ingredient_name, i.unit, u.name AS user_name
             FROM stock_movements s JOIN ingredients i ON i.id = s.ingredient_id
             LEFT JOIN users u ON u.id = s.user_id WHERE 1=1"""
    args = []
    if iid := request.args.get("ingredient_id"):
        if not iid.isdigit():
            raise ApiError(400, "ingredient_id must be an integer")
        sql += " AND s.ingredient_id = ?"
        args.append(int(iid))
    if (reason := request.args.get("reason")) in ("purchase", "usage", "waste", "adjustment"):
        sql += " AND s.reason = ?"
        args.append(reason)
    sql += " ORDER BY s.created_at DESC, s.id DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": items, "total": total, "page": page, "per_page": per_page}
