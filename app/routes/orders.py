"""Orders: POS and online ordering, kitchen workflow, payments and invoices."""
from collections import defaultdict
from datetime import datetime

from flask import Blueprint, g, request

from .. import db
from ..security import (MANAGEMENT, STAFF, ApiError, audit, auth_required, body, page_args,
                        parse_iso, validate)

bp = Blueprint("orders", __name__)

STATUSES = ["pending", "preparing", "ready", "served", "completed", "cancelled"]
OPEN = ("pending", "preparing", "ready", "served")
TRANSITIONS = {
    "pending": {"preparing", "cancelled"},
    "preparing": {"ready", "cancelled"},
    "ready": {"served", "completed"},
    "served": {"completed"},
    "completed": set(),
    "cancelled": set(),
}
# Which roles may move an order into each status.
STATUS_ROLES = {
    "preparing": {"admin", "manager", "chef"},
    "ready": {"admin", "manager", "chef"},
    "served": {"admin", "manager", "waiter"},
    "completed": {"admin", "manager", "waiter"},
    "cancelled": {"admin", "manager", "waiter", "customer"},
}
ITEM_LINE = {"menu_item_id": {"type": int, "required": True, "min": 1},
             "quantity": {"type": int, "required": True, "min": 1, "max": 50},
             "notes": {"type": str, "maxlen": 200}}


# ---------------------------------------------------------------- helpers
def _load(oid):
    order = db.row(
        """SELECT o.*, t.number AS table_number, c.name AS customer_name, c.phone AS customer_phone,
                  w.name AS waiter_name
           FROM orders o LEFT JOIN dining_tables t ON t.id = o.table_id
           LEFT JOIN users c ON c.id = o.customer_id LEFT JOIN users w ON w.id = o.waiter_id
           WHERE o.id = ?""", (oid,))
    if not order or (g.user["role"] == "customer" and order["customer_id"] != g.user["id"]):
        raise ApiError(404, "Order not found")
    order["items"] = db.rows("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (oid,))
    return order


def _validate_lines(lines):
    if not isinstance(lines, list) or not lines:
        raise ApiError(422, "Please correct the highlighted fields", {"items": "Add at least one item"})
    if len(lines) > 60:
        raise ApiError(422, "Please correct the highlighted fields", {"items": "Too many lines in one order"})
    merged = {}
    for idx, line in enumerate(lines):
        try:
            clean = validate(line, ITEM_LINE)
        except ApiError as err:
            raise ApiError(422, "Please correct the order items", {f"items[{idx}]": err.details})
        item = db.row("""SELECT m.id, m.name, m.price, m.is_available, c.is_active FROM menu_items m
                         JOIN categories c ON c.id = m.category_id WHERE m.id = ? AND m.is_deleted = 0""",
                      (clean["menu_item_id"],))
        if not item:
            raise ApiError(422, "Please correct the order items", {f"items[{idx}]": "Unknown menu item"})
        if not item["is_available"] or not item["is_active"]:
            raise ApiError(409, f"{item['name']} is currently unavailable")
        key = (item["id"], clean.get("notes") or "")
        if key in merged:
            merged[key]["quantity"] += clean["quantity"]
        else:
            merged[key] = {"item": item, "quantity": clean["quantity"], "notes": clean.get("notes")}
    for line in merged.values():
        if line["quantity"] > 50:
            raise ApiError(422, f"Maximum 50 of {line['item']['name']} per order")
    return list(merged.values())


def ingredient_needs(item_qty):
    """item_qty: {menu_item_id: qty} -> {ingredient_id: required_qty}."""
    needs = defaultdict(float)
    for mid, qty in item_qty.items():
        for r in db.rows("SELECT ingredient_id, quantity FROM recipe_items WHERE menu_item_id = ?", (mid,)):
            needs[r["ingredient_id"]] += r["quantity"] * qty
    return needs


def check_stock(item_qty):
    short = []
    for ing_id, need in ingredient_needs(item_qty).items():
        ing = db.row("SELECT name, unit, stock_qty FROM ingredients WHERE id = ?", (ing_id,))
        if ing["stock_qty"] + 1e-9 < need:
            short.append(f"{ing['name']} (need {need:g} {ing['unit']}, have {ing['stock_qty']:g})")
    if short:
        raise ApiError(409, "Not enough stock to prepare this order: " + "; ".join(short))


def deduct_stock(item_qty, order_number):
    check_stock(item_qty)
    for ing_id, need in ingredient_needs(item_qty).items():
        db.execute("UPDATE ingredients SET stock_qty = ROUND(stock_qty - ?, 3), updated_at = datetime('now','localtime') "
                   "WHERE id = ?", (need, ing_id))
        db.execute("INSERT INTO stock_movements (ingredient_id, change_qty, reason, reference, user_id) "
                   "VALUES (?,?, 'usage', ?, ?)", (ing_id, -round(need, 3), f"Order {order_number}", g.user["id"]))


def _item_qty(order_id):
    out = defaultdict(int)
    for r in db.rows("SELECT menu_item_id, quantity FROM order_items WHERE order_id = ? AND menu_item_id IS NOT NULL",
                     (order_id,)):
        out[r["menu_item_id"]] += r["quantity"]
    return out


def recalc(order_id, discount=None):
    subtotal = db.scalar("SELECT COALESCE(SUM(unit_price * quantity), 0) FROM order_items WHERE order_id = ?",
                         (order_id,))
    tax_rate = float(db.get_setting("tax_rate", "0.16"))
    if discount is None:
        discount = db.scalar("SELECT discount FROM orders WHERE id = ?", (order_id,)) or 0
    discount = min(discount, subtotal)
    tax = round((subtotal - discount) * tax_rate, 2)
    total = round(subtotal - discount + tax, 2)
    db.execute("UPDATE orders SET subtotal = ?, discount = ?, tax = ?, total = ?, updated_at = datetime('now','localtime') "
               "WHERE id = ?", (round(subtotal, 2), round(discount, 2), tax, total, order_id))


def _free_table(order, status="cleaning"):
    if order["table_id"] and not db.scalar(
            "SELECT 1 FROM orders WHERE table_id = ? AND id != ? AND status NOT IN ('completed','cancelled')",
            (order["table_id"], order["id"])):
        db.execute("UPDATE dining_tables SET status = ? WHERE id = ?", (status, order["table_id"]))


# ---------------------------------------------------------------- endpoints
@bp.get("/orders")
@auth_required()
def list_orders():
    page, per_page = page_args(25)
    sql = """SELECT o.id, o.order_number, o.order_type, o.status, o.payment_status, o.payment_method, o.total,
                    o.created_at, o.updated_at, t.number AS table_number, c.name AS customer_name,
                    w.name AS waiter_name,
                    (SELECT SUM(quantity) FROM order_items oi WHERE oi.order_id = o.id) AS item_count
             FROM orders o LEFT JOIN dining_tables t ON t.id = o.table_id
             LEFT JOIN users c ON c.id = o.customer_id LEFT JOIN users w ON w.id = o.waiter_id WHERE 1=1"""
    args = []
    role = g.user["role"]
    if role == "customer":
        sql += " AND o.customer_id = ?"
        args.append(g.user["id"])
    statuses = [s for s in request.args.get("status", "").split(",") if s in STATUSES]
    if request.args.get("open") == "1":
        statuses = list(OPEN)
    if statuses:
        sql += f" AND o.status IN ({','.join('?' * len(statuses))})"
        args += statuses
    if (otype := request.args.get("order_type")) in ("dine_in", "takeaway", "delivery"):
        sql += " AND o.order_type = ?"
        args.append(otype)
    if date := request.args.get("date"):
        parse_iso(date, "date")
        sql += " AND date(o.created_at) = date(?)"
        args.append(date)
    if q := request.args.get("q", "").strip():
        sql += " AND (o.order_number LIKE ? OR c.name LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY o.created_at DESC, o.id DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": items, "total": total, "page": page, "per_page": per_page}


@bp.get("/orders/kitchen")
@auth_required(*STAFF)
def kitchen_queue():
    orders = db.rows(
        """SELECT o.id, o.order_number, o.order_type, o.status, o.notes, o.created_at, o.updated_at,
                  t.number AS table_number,
                  CAST((julianday('now','localtime') - julianday(o.created_at)) * 1440 AS INTEGER) AS age_minutes
           FROM orders o LEFT JOIN dining_tables t ON t.id = o.table_id
           WHERE o.status IN ('pending','preparing','ready') ORDER BY o.created_at ASC LIMIT 100""")
    for o in orders:
        o["items"] = db.rows("SELECT item_name, quantity, notes FROM order_items WHERE order_id = ?", (o["id"],))
    return {"items": orders}


@bp.get("/orders/<int:oid>")
@auth_required()
def get_order(oid):
    return _load(oid)


@bp.post("/orders")
@auth_required()
def create_order():
    role = g.user["role"]
    if role == "chef":
        raise ApiError(403, "Kitchen staff cannot create orders")
    raw = body()
    data = validate(raw, {
        "order_type": {"type": str, "required": True, "choices": ["dine_in", "takeaway", "delivery"]},
        "table_id": {"type": int, "min": 1},
        "customer_id": {"type": int, "min": 1},
        "delivery_address": {"type": str, "maxlen": 300},
        "notes": {"type": str, "maxlen": 300},
        "items": {"type": list, "required": True},
    })
    lines = _validate_lines(data["items"])
    customer_id, table_id = data.get("customer_id"), data.get("table_id")
    if role == "customer":
        if data["order_type"] == "dine_in":
            raise ApiError(422, "Please correct the highlighted fields",
                           {"order_type": "Online orders can be takeaway or delivery"})
        customer_id, table_id = g.user["id"], None
    elif customer_id and not db.scalar("SELECT 1 FROM users WHERE id = ? AND role = 'customer'", (customer_id,)):
        raise ApiError(422, "Please correct the highlighted fields", {"customer_id": "Unknown customer"})
    if data["order_type"] == "dine_in":
        if not table_id:
            raise ApiError(422, "Please correct the highlighted fields", {"table_id": "Choose a table"})
        if not db.scalar("SELECT 1 FROM dining_tables WHERE id = ?", (table_id,)):
            raise ApiError(422, "Please correct the highlighted fields", {"table_id": "Unknown table"})
    else:
        table_id = None
    if data["order_type"] == "delivery" and not data.get("delivery_address"):
        raise ApiError(422, "Please correct the highlighted fields",
                       {"delivery_address": "Delivery address is required"})

    item_qty = defaultdict(int)
    for line in lines:
        item_qty[line["item"]["id"]] += line["quantity"]
    check_stock(item_qty)

    oid = db.execute(
        """INSERT INTO orders (order_number, order_type, table_id, customer_id, waiter_id, delivery_address, notes)
           VALUES (?,?,?,?,?,?,?)""",
        (f"TMP-{datetime.now().timestamp()}", data["order_type"], table_id, customer_id,
         g.user["id"] if role in STAFF else None, data.get("delivery_address"), data.get("notes")))
    order_number = f"RL-{datetime.now():%y%m%d}-{oid:05d}"
    db.execute("UPDATE orders SET order_number = ? WHERE id = ?", (order_number, oid))
    for line in lines:
        db.execute("INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price, quantity, notes) "
                   "VALUES (?,?,?,?,?,?)",
                   (oid, line["item"]["id"], line["item"]["name"], line["item"]["price"], line["quantity"],
                    line["notes"]))
    recalc(oid, 0)
    if table_id:
        db.execute("UPDATE dining_tables SET status = 'occupied' WHERE id = ?", (table_id,))
    audit("create", "order", oid, {"order_number": order_number})
    db.commit()
    return _load(oid), 201


@bp.post("/orders/<int:oid>/items")
@auth_required("admin", "manager", "waiter")
def add_items(oid):
    order = _load(oid)
    if order["status"] not in OPEN or order["payment_status"] != "unpaid":
        raise ApiError(409, "Items can only be added to open, unpaid orders")
    raw = body()
    lines = _validate_lines(raw.get("items") if isinstance(raw, dict) else None)
    item_qty = defaultdict(int)
    for line in lines:
        item_qty[line["item"]["id"]] += line["quantity"]
    if order["stock_deducted"]:
        deduct_stock(item_qty, order["order_number"])
    else:
        check_stock(item_qty)
    for line in lines:
        db.execute("INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price, quantity, notes) "
                   "VALUES (?,?,?,?,?,?)",
                   (oid, line["item"]["id"], line["item"]["name"], line["item"]["price"], line["quantity"],
                    line["notes"]))
    if order["status"] in ("ready", "served"):
        db.execute("UPDATE orders SET status = 'preparing' WHERE id = ?", (oid,))
    recalc(oid)
    audit("add_items", "order", oid, {"lines": len(lines)})
    db.commit()
    return _load(oid)


@bp.delete("/orders/<int:oid>/items/<int:line_id>")
@auth_required("admin", "manager", "waiter")
def remove_item(oid, line_id):
    order = _load(oid)
    if order["status"] != "pending":
        raise ApiError(409, "Items can only be removed before the kitchen starts preparing")
    if not db.scalar("SELECT 1 FROM order_items WHERE id = ? AND order_id = ?", (line_id, oid)):
        raise ApiError(404, "Order line not found")
    if len(order["items"]) == 1:
        raise ApiError(409, "An order needs at least one item. Cancel the order instead.")
    db.execute("DELETE FROM order_items WHERE id = ?", (line_id,))
    recalc(oid)
    audit("remove_item", "order", oid, {"line_id": line_id})
    db.commit()
    return _load(oid)


@bp.patch("/orders/<int:oid>/status")
@auth_required()
def update_status(oid):
    order = _load(oid)
    data = validate(body(), {"status": {"type": str, "required": True, "choices": STATUSES},
                             "reason": {"type": str, "maxlen": 200}})
    new, role = data["status"], g.user["role"]
    if new == order["status"]:
        return order
    if new not in TRANSITIONS[order["status"]]:
        raise ApiError(409, f"Cannot move an order from {order['status']} to {new}")
    if role not in STATUS_ROLES.get(new, set()):
        raise ApiError(403, "Your role cannot set this status")
    if role == "customer" and order["status"] != "pending":
        raise ApiError(409, "The kitchen has started this order, so it can no longer be cancelled online")
    if new == "completed" and order["payment_status"] != "paid":
        raise ApiError(409, "Record payment before completing the order")
    if new == "preparing" and not order["stock_deducted"]:
        deduct_stock(_item_qty(oid), order["order_number"])
        db.execute("UPDATE orders SET stock_deducted = 1 WHERE id = ?", (oid,))
    extra = ", completed_at = datetime('now','localtime')" if new in ("completed", "cancelled") else ""
    db.execute(f"UPDATE orders SET status = ?, updated_at = datetime('now','localtime'){extra} WHERE id = ?", (new, oid))
    if new == "cancelled":
        if order["payment_status"] == "paid":
            db.execute("UPDATE orders SET payment_status = 'refunded' WHERE id = ?", (oid,))
        _free_table(order, "available")
    elif new == "completed":
        _free_table(order, "cleaning")
    audit("status", "order", oid, {"from": order["status"], "to": new, "reason": data.get("reason")})
    db.commit()
    return _load(oid)


@bp.post("/orders/<int:oid>/pay")
@auth_required("admin", "manager", "waiter")
def pay(oid):
    order = _load(oid)
    if order["status"] == "cancelled":
        raise ApiError(409, "Cannot take payment for a cancelled order")
    if order["payment_status"] == "paid":
        raise ApiError(409, "This order is already paid")
    data = validate(body(), {
        "payment_method": {"type": str, "required": True, "choices": ["cash", "card", "wallet"]},
        "discount_percent": {"type": float, "min": 0, "max": 100, "default": 0},
        "amount_received": {"type": float, "min": 0, "max": 10_000_000},
    })
    max_disc = 100 if g.user["role"] in MANAGEMENT else 10
    if data["discount_percent"] > max_disc:
        raise ApiError(403, f"Your role can give at most {max_disc}% discount")
    discount = round(order["subtotal"] * data["discount_percent"] / 100, 2)
    recalc(oid, discount)
    total = db.scalar("SELECT total FROM orders WHERE id = ?", (oid,))
    change = None
    if data["payment_method"] == "cash":
        received = data.get("amount_received", total)
        if received + 1e-9 < total:
            raise ApiError(422, "Please correct the highlighted fields",
                           {"amount_received": f"Amount is less than the total (Rs {total:,.2f})"})
        change = round(received - total, 2)
    db.execute("UPDATE orders SET payment_status = 'paid', payment_method = ?, updated_at = datetime('now','localtime') "
               "WHERE id = ?", (data["payment_method"], oid))
    if order["status"] == "served":
        db.execute("UPDATE orders SET status = 'completed', completed_at = datetime('now','localtime') WHERE id = ?", (oid,))
        _free_table(order, "cleaning")
    audit("payment", "order", oid, {"method": data["payment_method"], "total": total,
                                    "discount_percent": data["discount_percent"]})
    db.commit()
    result = _load(oid)
    result["change_due"] = change
    return result


@bp.get("/orders/<int:oid>/invoice")
@auth_required()
def invoice(oid):
    order = _load(oid)
    return {
        "restaurant": {"name": db.get_setting("restaurant_name", "RestoLux"),
                       "address": db.get_setting("address", ""),
                       "phone": db.get_setting("phone", ""),
                       "ntn": db.get_setting("ntn", "")},
        "tax_rate": float(db.get_setting("tax_rate", "0.16")),
        "currency": db.get_setting("currency", "PKR"),
        "order": order,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
