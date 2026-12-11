"""Business analytics: KPIs, sales trends, product mix, peak hours and staff performance."""
import csv
import io
from datetime import date, timedelta

from flask import Blueprint, Response, request

from .. import db
from ..security import MANAGEMENT, ApiError, auth_required

bp = Blueprint("analytics", __name__)

REVENUE_FILTER = "o.status != 'cancelled' AND o.payment_status = 'paid'"


def _days():
    try:
        days = int(request.args.get("days", "30"))
    except ValueError:
        raise ApiError(400, "days must be an integer")
    if not 1 <= days <= 365:
        raise ApiError(400, "days must be between 1 and 365")
    return days


def _range(days, offset=0):
    """Complete days only: the window ends yesterday (today is reported separately)."""
    end = date.today() - timedelta(days=offset)
    return (end - timedelta(days=days)).isoformat(), end.isoformat()


def _period_stats(start, end):
    return db.row(f"""SELECT COUNT(*) AS orders, COALESCE(SUM(o.total), 0) AS revenue,
                             COALESCE(AVG(o.total), 0) AS avg_order_value,
                             COUNT(DISTINCT o.customer_id) AS customers
                      FROM orders o WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?""",
                  (start, end))


def _change(cur, prev):
    return round((cur - prev) / prev * 100, 1) if prev else None


@bp.get("/analytics/summary")
@auth_required(*MANAGEMENT)
def summary():
    days = _days()
    cur = _period_stats(*_range(days))
    prev = _period_stats(*_range(days, days))
    today = date.today().isoformat()
    today_stats = db.row(
        """SELECT COUNT(*) AS orders,
                  COALESCE(SUM(CASE WHEN o.payment_status = 'paid' THEN o.total END), 0) AS revenue
           FROM orders o WHERE o.status != 'cancelled' AND date(o.created_at) = ?""", (today,))
    live = db.row("""SELECT
            SUM(status = 'pending') AS pending, SUM(status = 'preparing') AS preparing,
            SUM(status = 'ready') AS ready, SUM(status = 'served') AS served
        FROM orders WHERE status IN ('pending','preparing','ready','served')""")
    start, end = _range(days)
    sentiment = db.rows("""SELECT sentiment_label AS label, COUNT(*) AS count FROM reviews
                           WHERE date(created_at) >= ? AND date(created_at) < ? GROUP BY sentiment_label""",
                        (start, end))
    return {
        "days": days,
        "revenue": round(cur["revenue"], 2), "revenue_change_pct": _change(cur["revenue"], prev["revenue"]),
        "orders": cur["orders"], "orders_change_pct": _change(cur["orders"], prev["orders"]),
        "avg_order_value": round(cur["avg_order_value"], 2),
        "aov_change_pct": _change(cur["avg_order_value"], prev["avg_order_value"]),
        "unique_customers": cur["customers"],
        "today": {"orders": today_stats["orders"], "revenue": round(today_stats["revenue"], 2)},
        "live_orders": {k: v or 0 for k, v in live.items()},
        "tables": db.row("""SELECT COUNT(*) AS total, SUM(status = 'occupied') AS occupied,
                                   SUM(status = 'available') AS available FROM dining_tables"""),
        "low_stock": db.scalar("SELECT COUNT(*) FROM ingredients WHERE stock_qty <= reorder_level"),
        "avg_rating": db.scalar("SELECT ROUND(AVG(rating), 2) FROM reviews WHERE date(created_at) >= ?", (start,)),
        "sentiment": {s["label"]: s["count"] for s in sentiment if s["label"]},
        "upcoming_reservations": db.scalar(
            "SELECT COUNT(*) FROM reservations WHERE date(reserved_for) = ? AND status IN ('pending','confirmed')",
            (today,)),
    }


@bp.get("/analytics/sales")
@auth_required(*MANAGEMENT)
def sales():
    days = _days()
    start, end = _range(days)
    data = {r["day"]: r for r in db.rows(
        f"""SELECT date(o.created_at) AS day, COUNT(*) AS orders, ROUND(SUM(o.total), 2) AS revenue
            FROM orders o WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY day""", (start, end))}
    series, d = [], date.fromisoformat(start)
    while d.isoformat() < end:
        r = data.get(d.isoformat(), {})
        series.append({"date": d.isoformat(), "orders": r.get("orders", 0), "revenue": r.get("revenue", 0)})
        d += timedelta(days=1)
    return {"days": days, "series": series}


@bp.get("/analytics/top-items")
@auth_required(*MANAGEMENT)
def top_items():
    days = _days()
    try:
        limit = min(50, max(1, int(request.args.get("limit", "10"))))
    except ValueError:
        raise ApiError(400, "limit must be an integer")
    start, end = _range(days)
    return {"items": db.rows(
        f"""SELECT oi.item_name AS name, SUM(oi.quantity) AS quantity,
                   ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue
            FROM order_items oi JOIN orders o ON o.id = oi.order_id
            WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY oi.item_name ORDER BY quantity DESC LIMIT ?""", (start, end, limit))}


@bp.get("/analytics/categories")
@auth_required(*MANAGEMENT)
def categories():
    start, end = _range(_days())
    return {"items": db.rows(
        f"""SELECT c.name, SUM(oi.quantity) AS quantity, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue
            FROM order_items oi JOIN orders o ON o.id = oi.order_id
            JOIN menu_items m ON m.id = oi.menu_item_id JOIN categories c ON c.id = m.category_id
            WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY c.id ORDER BY revenue DESC""", (start, end))}


@bp.get("/analytics/peak-hours")
@auth_required(*MANAGEMENT)
def peak_hours():
    start, end = _range(_days())
    cells = db.rows(
        f"""SELECT CAST(strftime('%w', o.created_at) AS INTEGER) AS dow,
                   CAST(strftime('%H', o.created_at) AS INTEGER) AS hour, COUNT(*) AS orders
            FROM orders o WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY dow, hour""", (start, end))
    return {"cells": cells}


@bp.get("/analytics/order-types")
@auth_required(*MANAGEMENT)
def order_types():
    start, end = _range(_days())
    return {"items": db.rows(
        f"""SELECT o.order_type AS type, COUNT(*) AS orders, ROUND(SUM(o.total), 2) AS revenue
            FROM orders o WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY o.order_type ORDER BY revenue DESC""", (start, end)),
        "payment_methods": db.rows(
        f"""SELECT o.payment_method AS method, COUNT(*) AS orders, ROUND(SUM(o.total), 2) AS revenue
            FROM orders o WHERE {REVENUE_FILTER} AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY o.payment_method ORDER BY revenue DESC""", (start, end))}


@bp.get("/analytics/staff")
@auth_required(*MANAGEMENT)
def staff():
    start, end = _range(_days())
    return {"items": db.rows(
        f"""SELECT u.name, COUNT(o.id) AS orders, ROUND(SUM(o.total), 2) AS revenue,
                   ROUND(AVG(o.total), 2) AS avg_order_value
            FROM orders o JOIN users u ON u.id = o.waiter_id
            WHERE {REVENUE_FILTER} AND u.role = 'waiter' AND date(o.created_at) >= ? AND date(o.created_at) < ?
            GROUP BY u.id ORDER BY revenue DESC""", (start, end))}


@bp.get("/analytics/export")
@auth_required(*MANAGEMENT)
def export_csv():
    start, end = _range(_days())
    data = db.rows(
        """SELECT o.order_number, o.created_at, o.order_type, o.status, o.payment_status, o.payment_method,
                  o.subtotal, o.discount, o.tax, o.total, t.number AS table_number, c.name AS customer,
                  w.name AS waiter
           FROM orders o LEFT JOIN dining_tables t ON t.id = o.table_id
           LEFT JOIN users c ON c.id = o.customer_id LEFT JOIN users w ON w.id = o.waiter_id
           WHERE date(o.created_at) >= ? AND date(o.created_at) < ? ORDER BY o.created_at""", (start, end))
    buf = io.StringIO()
    fields = ["order_number", "created_at", "order_type", "status", "payment_status", "payment_method",
              "subtotal", "discount", "tax", "total", "table_number", "customer", "waiter"]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in data:
        # Neutralise spreadsheet formula injection in text cells.
        writer.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+-@" else v) for k, v in r.items()})
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=restolux-orders-{start}-to-{end}.csv"})
