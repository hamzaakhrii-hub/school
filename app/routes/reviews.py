"""Customer reviews with automatic sentiment and aspect analysis."""
import json

from flask import Blueprint, g, request

from .. import db
from ..ml import sentiment
from ..security import MANAGEMENT, STAFF, ApiError, audit, auth_required, body, page_args, validate

bp = Blueprint("reviews", __name__)


def _decode(r):
    r["aspects"] = json.loads(r["aspects"]) if r.get("aspects") else []
    return r


@bp.get("/reviews")
@auth_required()
def list_reviews():
    page, per_page = page_args(20)
    sql = """SELECT r.*, u.name AS customer_name, o.order_number FROM reviews r
             LEFT JOIN users u ON u.id = r.customer_id LEFT JOIN orders o ON o.id = r.order_id WHERE 1=1"""
    args = []
    if g.user["role"] == "customer":
        sql += " AND r.customer_id = ?"
        args.append(g.user["id"])
    if (s := request.args.get("sentiment")) in ("positive", "neutral", "negative"):
        sql += " AND r.sentiment_label = ?"
        args.append(s)
    if (rating := request.args.get("rating", "")).isdigit():
        sql += " AND r.rating = ?"
        args.append(int(rating))
    sql += " ORDER BY r.created_at DESC, r.id DESC"
    items, total = db.paginate(sql, args, page, per_page)
    return {"items": [_decode(i) for i in items], "total": total, "page": page, "per_page": per_page}


@bp.get("/reviews/public")
def public_reviews():
    items = db.rows("""SELECT r.rating, r.comment, r.created_at, u.name AS customer_name FROM reviews r
                       JOIN users u ON u.id = r.customer_id
                       WHERE r.rating >= 4 AND u.is_active = 1 ORDER BY r.created_at DESC LIMIT 6""")
    for i in items:  # show first name only
        i["customer_name"] = (i["customer_name"] or "Guest").split()[0]
    # Only reviews from active accounts are shown publicly (sample accounts are excluded once disabled).
    stats = db.row("""SELECT COUNT(*) AS count, ROUND(AVG(r.rating), 2) AS average FROM reviews r
                      JOIN users u ON u.id = r.customer_id WHERE u.is_active = 1""")
    return {"items": items, "stats": stats}


@bp.post("/reviews")
@auth_required("customer")
def create_review():
    data = validate(body(), {
        "order_id": {"type": int, "min": 1},
        "rating": {"type": int, "required": True, "min": 1, "max": 5},
        "comment": {"type": str, "required": True, "minlen": 3, "maxlen": 1000},
    })
    if oid := data.get("order_id"):
        order = db.row("SELECT customer_id, status FROM orders WHERE id = ?", (oid,))
        if not order or order["customer_id"] != g.user["id"]:
            raise ApiError(422, "Please correct the highlighted fields", {"order_id": "Order not found"})
        if order["status"] != "completed":
            raise ApiError(409, "You can review an order after it is completed")
        if db.scalar("SELECT 1 FROM reviews WHERE order_id = ?", (oid,)):
            raise ApiError(409, "You have already reviewed this order")
    result = sentiment.analyze(data["comment"])
    rid = db.execute(
        """INSERT INTO reviews (customer_id, order_id, rating, comment, sentiment_label, sentiment_score, aspects)
           VALUES (?,?,?,?,?,?,?)""",
        (g.user["id"], data.get("order_id"), data["rating"], data["comment"], result["label"],
         result["score"], json.dumps(result["aspects"])))
    audit("create", "review", rid)
    db.commit()
    return _decode(db.row("SELECT * FROM reviews WHERE id = ?", (rid,))), 201


@bp.patch("/reviews/<int:rid>/reply")
@auth_required(*STAFF)
def reply(rid):
    if not db.scalar("SELECT 1 FROM reviews WHERE id = ?", (rid,)):
        raise ApiError(404, "Review not found")
    data = validate(body(), {"staff_reply": {"type": str, "required": True, "maxlen": 1000}})
    db.execute("UPDATE reviews SET staff_reply = ? WHERE id = ?", (data["staff_reply"], rid))
    audit("reply", "review", rid)
    db.commit()
    return _decode(db.row("SELECT * FROM reviews WHERE id = ?", (rid,)))


@bp.delete("/reviews/<int:rid>")
@auth_required(*MANAGEMENT)
def delete_review(rid):
    if not db.scalar("SELECT 1 FROM reviews WHERE id = ?", (rid,)):
        raise ApiError(404, "Review not found")
    db.execute("DELETE FROM reviews WHERE id = ?", (rid,))
    audit("delete", "review", rid)
    db.commit()
    return {"message": "Review deleted"}
