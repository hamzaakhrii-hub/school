"""Menu categories, menu items and their recipes."""
import re

from flask import Blueprint, g, request

from .. import db
from ..security import MANAGEMENT, ApiError, audit, auth_required, body, validate

bp = Blueprint("menu", __name__)

URL_RE = re.compile(r"^(https://|/)[^\s<>\"']{1,490}$")

CATEGORY_SCHEMA = {
    "name": {"type": str, "required": True, "minlen": 2, "maxlen": 60},
    "description": {"type": str, "maxlen": 300},
    "sort_order": {"type": int, "min": 0, "max": 1000, "default": 0},
    "is_active": {"type": bool, "default": True},
}

ITEM_SCHEMA = {
    "category_id": {"type": int, "required": True, "min": 1},
    "name": {"type": str, "required": True, "minlen": 2, "maxlen": 80},
    "description": {"type": str, "maxlen": 500},
    "price": {"type": float, "required": True, "min": 0, "max": 1_000_000},
    "image_url": {"type": str, "maxlen": 500, "pattern": URL_RE,
                  "pattern_msg": "Use an https:// image link", "nullable": True},
    "is_available": {"type": bool, "default": True},
    "is_veg": {"type": bool, "default": False},
    "spice_level": {"type": int, "min": 0, "max": 3, "default": 0},
    "prep_minutes": {"type": int, "min": 1, "max": 240, "default": 15},
    "recipe": {"type": list},
}


# ---------------------------------------------------------------- categories
@bp.get("/categories")
def list_categories():
    return {"items": db.rows(
        """SELECT c.*, (SELECT COUNT(*) FROM menu_items m
                        WHERE m.category_id = c.id AND m.is_deleted = 0) AS item_count
           FROM categories c ORDER BY sort_order, name""")}


@bp.post("/categories")
@auth_required(*MANAGEMENT)
def create_category():
    data = validate(body(), CATEGORY_SCHEMA)
    if db.scalar("SELECT 1 FROM categories WHERE name = ?", (data["name"],)):
        raise ApiError(409, "A category with this name already exists", {"name": "Already exists"})
    cid = db.execute("INSERT INTO categories (name, description, sort_order, is_active) VALUES (?,?,?,?)",
                     (data["name"], data.get("description"), data["sort_order"], int(data["is_active"])))
    audit("create", "category", cid)
    db.commit()
    return db.row("SELECT * FROM categories WHERE id = ?", (cid,)), 201


@bp.patch("/categories/<int:cid>")
@auth_required(*MANAGEMENT)
def update_category(cid):
    if not db.scalar("SELECT 1 FROM categories WHERE id = ?", (cid,)):
        raise ApiError(404, "Category not found")
    data = validate(body(), CATEGORY_SCHEMA, partial=True)
    if "name" in data and db.scalar("SELECT 1 FROM categories WHERE name = ? AND id != ?", (data["name"], cid)):
        raise ApiError(409, "A category with this name already exists", {"name": "Already exists"})
    if "is_active" in data:
        data["is_active"] = int(data["is_active"])
    if not data:
        raise ApiError(400, "Nothing to update")
    db.execute(f"UPDATE categories SET {', '.join(f'{k} = ?' for k in data)} WHERE id = ?", (*data.values(), cid))
    audit("update", "category", cid, data)
    db.commit()
    return db.row("SELECT * FROM categories WHERE id = ?", (cid,))


@bp.delete("/categories/<int:cid>")
@auth_required(*MANAGEMENT)
def delete_category(cid):
    if not db.scalar("SELECT 1 FROM categories WHERE id = ?", (cid,)):
        raise ApiError(404, "Category not found")
    if db.scalar("SELECT COUNT(*) FROM menu_items WHERE category_id = ? AND is_deleted = 0", (cid,)):
        raise ApiError(409, "Move or delete the items in this category first")
    if db.scalar("SELECT COUNT(*) FROM menu_items WHERE category_id = ?", (cid,)):
        db.execute("UPDATE categories SET is_active = 0 WHERE id = ?", (cid,))
        msg = "Category archived (it is referenced by past items)"
    else:
        db.execute("DELETE FROM categories WHERE id = ?", (cid,))
        msg = "Category deleted"
    audit("delete", "category", cid)
    db.commit()
    return {"message": msg}


# ---------------------------------------------------------------- menu items
def _item_with_recipe(mid):
    item = db.row(
        """SELECT m.*, c.name AS category_name FROM menu_items m
           JOIN categories c ON c.id = m.category_id WHERE m.id = ? AND m.is_deleted = 0""", (mid,))
    if not item:
        raise ApiError(404, "Menu item not found")
    item["recipe"] = db.rows(
        """SELECT r.ingredient_id, i.name, i.unit, r.quantity FROM recipe_items r
           JOIN ingredients i ON i.id = r.ingredient_id WHERE r.menu_item_id = ? ORDER BY i.name""", (mid,))
    return item


def _save_recipe(mid, recipe):
    errors = {}
    clean = {}
    for idx, line in enumerate(recipe):
        if not isinstance(line, dict):
            errors[f"recipe[{idx}]"] = "Invalid recipe line"
            continue
        try:
            ing_id, qty = int(line.get("ingredient_id")), float(line.get("quantity"))
        except (TypeError, ValueError):
            errors[f"recipe[{idx}]"] = "ingredient_id and quantity are required"
            continue
        if qty <= 0 or qty > 100000:
            errors[f"recipe[{idx}]"] = "Quantity must be greater than 0"
        elif not db.scalar("SELECT 1 FROM ingredients WHERE id = ?", (ing_id,)):
            errors[f"recipe[{idx}]"] = "Unknown ingredient"
        else:
            clean[ing_id] = qty
    if errors:
        raise ApiError(422, "Please correct the recipe", errors)
    db.execute("DELETE FROM recipe_items WHERE menu_item_id = ?", (mid,))
    for ing_id, qty in clean.items():
        db.execute("INSERT INTO recipe_items (menu_item_id, ingredient_id, quantity) VALUES (?,?,?)",
                   (mid, ing_id, qty))


@bp.get("/menu")
def list_menu():
    sql = """SELECT m.id, m.category_id, c.name AS category_name, m.name, m.description, m.price,
                    m.image_url, m.is_available, m.is_veg, m.spice_level, m.prep_minutes,
                    COALESCE((SELECT ROUND(AVG(r.rating),1) FROM reviews r
                              JOIN order_items oi ON oi.order_id = r.order_id
                              WHERE oi.menu_item_id = m.id), NULL) AS avg_rating
             FROM menu_items m JOIN categories c ON c.id = m.category_id
             WHERE m.is_deleted = 0"""
    args = []
    if request.args.get("available") == "1":
        sql += " AND m.is_available = 1 AND c.is_active = 1"
    if cat := request.args.get("category_id"):
        if not cat.isdigit():
            raise ApiError(400, "category_id must be an integer")
        sql += " AND m.category_id = ?"
        args.append(int(cat))
    if q := request.args.get("q", "").strip():
        sql += " AND (m.name LIKE ? OR m.description LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    if request.args.get("veg") == "1":
        sql += " AND m.is_veg = 1"
    sql += " ORDER BY c.sort_order, m.name"
    return {"items": db.rows(sql, args)}


@bp.get("/menu/<int:mid>")
def get_menu_item(mid):
    return _item_with_recipe(mid)


@bp.post("/menu")
@auth_required(*MANAGEMENT)
def create_menu_item():
    data = validate(body(), ITEM_SCHEMA)
    if not db.scalar("SELECT 1 FROM categories WHERE id = ?", (data["category_id"],)):
        raise ApiError(422, "Please correct the highlighted fields", {"category_id": "Unknown category"})
    if db.scalar("SELECT 1 FROM menu_items WHERE name = ? AND is_deleted = 0", (data["name"],)):
        raise ApiError(409, "A menu item with this name already exists", {"name": "Already exists"})
    # Free the unique name if a soft-deleted item used it.
    db.execute("UPDATE menu_items SET name = name || ' (archived #' || id || ')' WHERE name = ? AND is_deleted = 1",
               (data["name"],))
    mid = db.execute(
        """INSERT INTO menu_items (category_id, name, description, price, image_url, is_available,
                                   is_veg, spice_level, prep_minutes) VALUES (?,?,?,?,?,?,?,?,?)""",
        (data["category_id"], data["name"], data.get("description"), round(data["price"], 2),
         data.get("image_url"), int(data["is_available"]), int(data["is_veg"]),
         data["spice_level"], data["prep_minutes"]))
    if data.get("recipe"):
        _save_recipe(mid, data["recipe"])
    audit("create", "menu_item", mid, {"name": data["name"], "price": data["price"]})
    db.commit()
    return _item_with_recipe(mid), 201


@bp.patch("/menu/<int:mid>")
@auth_required("admin", "manager", "chef")
def update_menu_item(mid):
    _item_with_recipe(mid)  # 404 check
    data = validate(body(), ITEM_SCHEMA, partial=True)
    if g.user["role"] == "chef" and set(data) - {"is_available"}:
        raise ApiError(403, "Kitchen staff can only change item availability")
    recipe = data.pop("recipe", None)
    if "category_id" in data and not db.scalar("SELECT 1 FROM categories WHERE id = ?", (data["category_id"],)):
        raise ApiError(422, "Please correct the highlighted fields", {"category_id": "Unknown category"})
    if "name" in data and db.scalar("SELECT 1 FROM menu_items WHERE name = ? AND id != ?", (data["name"], mid)):
        raise ApiError(409, "A menu item with this name already exists", {"name": "Already exists"})
    for key in ("is_available", "is_veg"):
        if key in data:
            data[key] = int(data[key])
    if "price" in data:
        data["price"] = round(data["price"], 2)
    if data:
        db.execute(f"UPDATE menu_items SET {', '.join(f'{k} = ?' for k in data)}, updated_at = datetime('now','localtime') "
                   f"WHERE id = ?", (*data.values(), mid))
    if recipe is not None:
        _save_recipe(mid, recipe)
    if not data and recipe is None:
        raise ApiError(400, "Nothing to update")
    audit("update", "menu_item", mid, data)
    db.commit()
    return _item_with_recipe(mid)


@bp.delete("/menu/<int:mid>")
@auth_required(*MANAGEMENT)
def delete_menu_item(mid):
    _item_with_recipe(mid)
    # Soft delete keeps historical orders and analytics consistent.
    db.execute("UPDATE menu_items SET is_deleted = 1, is_available = 0, updated_at = datetime('now','localtime') WHERE id = ?",
               (mid,))
    audit("delete", "menu_item", mid)
    db.commit()
    return {"message": "Menu item removed"}
