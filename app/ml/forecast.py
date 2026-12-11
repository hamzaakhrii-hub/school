"""Demand forecasting.

A single global GradientBoostingRegressor is trained over every menu item's daily
sales. Features capture weekly seasonality (day of week), recent level (7/28-day
means), last week's value and the item's long-run average. The model is evaluated on
the most recent 14 days against a seasonal-naive baseline (same weekday last week),
then refit on all data and rolled forward day by day to forecast the horizon.
"""
import logging
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
from flask import current_app

from .. import db
from . import TTLCache

_cache = TTLCache(600)
HISTORY_DAYS = 180
HOLDOUT_DAYS = 14
MIN_DAYS = 35


def _data_version():
    return db.scalar("SELECT COALESCE(MAX(id), 0) || '-' || COUNT(*) FROM orders")


def load_daily_sales(today=None):
    today = today or date.today()
    start = today - timedelta(days=HISTORY_DAYS)
    data = db.rows(
        """SELECT date(o.created_at) AS day, oi.menu_item_id AS item_id, SUM(oi.quantity) AS qty
           FROM order_items oi JOIN orders o ON o.id = oi.order_id
           JOIN menu_items m ON m.id = oi.menu_item_id
           WHERE o.status != 'cancelled' AND date(o.created_at) >= ? AND date(o.created_at) < ?
                 AND m.is_deleted = 0
           GROUP BY day, item_id""", (start.isoformat(), today.isoformat()))
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    df["day"] = pd.to_datetime(df["day"])
    pivot = df.pivot_table(index="day", columns="item_id", values="qty", aggfunc="sum")
    first_day = pivot.index.min()
    full_index = pd.date_range(first_day, pd.Timestamp(today) - pd.Timedelta(days=1), freq="D")
    return pivot.reindex(full_index).fillna(0.0)


def _features(history, day):
    """history: 1-D array of past daily quantities up to (not including) `day`."""
    h = np.asarray(history, dtype=float)
    dow = np.zeros(7)
    dow[day.weekday()] = 1
    lag7 = h[-7] if len(h) >= 7 else h.mean()
    roll7 = h[-7:].mean()
    roll28 = h[-28:].mean()
    long_mean = h.mean()
    return np.concatenate([dow, [lag7, roll7, roll28, long_mean, 1.0 if day.weekday() >= 4 else 0.0]])


def _training_rows(series_by_item, days, end):
    X, y = [], []
    for values in series_by_item.values():
        for i in range(28, end):
            X.append(_features(values[:i], days[i]))
            y.append(values[i])
    return np.array(X), np.array(y)


_train_lock = threading.Lock()
_last = {}  # horizon -> (timestamp, day, result): served while a newer model trains


def train_and_forecast(horizon=7):
    """Cached forecast. Training runs one at a time; when new orders arrive, the previous
    forecast (< 1 hour old, same day) is returned at once and a fresh one trains in the background."""
    key = (_data_version(), horizon, date.today().isoformat())
    if (cached := _cache.get(key)) is not None:
        return cached
    app = current_app._get_current_object()
    last = _last.get(horizon)
    if (last and not app.testing and last[1] == date.today().isoformat()
            and time.time() - last[0] < 3600):
        if _train_lock.acquire(blocking=False):
            def bg():
                try:
                    with app.app_context():
                        _train(horizon, (_data_version(), horizon, date.today().isoformat()))
                except Exception:  # keep serving the previous forecast
                    logging.getLogger(__name__).exception("background forecast failed")
                finally:
                    _train_lock.release()
            threading.Thread(target=bg, daemon=True).start()
        return last[2]
    with _train_lock:
        if (cached := _cache.get(key)) is not None:
            return cached
        return _train(horizon, key)


def _train(horizon, key):

    sales = load_daily_sales()
    items = {r["id"]: r for r in db.rows(
        "SELECT id, name, price, category_id FROM menu_items WHERE is_deleted = 0")}
    if sales.empty or len(sales) < MIN_DAYS:
        result = {"ready": False, "message": f"Need at least {MIN_DAYS} days of order history to forecast.",
                  "items": [], "daily_totals": [], "metrics": None}
        _cache.set(key, result)
        return result

    days = list(sales.index)
    series = {int(c): sales[c].to_numpy() for c in sales.columns if int(c) in items}

    # ---- evaluation on hold-out window
    split = len(days) - HOLDOUT_DAYS
    X_tr, y_tr = _training_rows(series, days, split)
    model = GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.05,
                                      subsample=0.9, random_state=42)
    model.fit(X_tr, y_tr)
    preds, actual, naive = [], [], []
    for values in series.values():
        for i in range(split, len(days)):
            preds.append(max(0.0, model.predict([_features(values[:i], days[i])])[0]))
            actual.append(values[i])
            naive.append(values[i - 7])
    mae = mean_absolute_error(actual, preds)
    naive_mae = mean_absolute_error(actual, naive)
    total_actual = float(np.sum(actual)) or 1.0
    metrics = {
        "model": "GradientBoostingRegressor (global, 200 trees)",
        "training_rows": int(len(y_tr)),
        "holdout_days": HOLDOUT_DAYS,
        "mae": round(mae, 3),
        "baseline_mae": round(naive_mae, 3),
        "improvement_vs_baseline_pct": round((naive_mae - mae) / naive_mae * 100, 1) if naive_mae else 0.0,
        "wape_pct": round(float(np.sum(np.abs(np.array(actual) - np.array(preds)))) / total_actual * 100, 1),
    }

    # ---- refit on everything, then roll forward
    X_all, y_all = _training_rows(series, days, len(days))
    model.fit(X_all, y_all)
    start = days[-1] + pd.Timedelta(days=1)
    future_days = [start + pd.Timedelta(days=d) for d in range(horizon)]
    out_items, totals = [], defaultdict(lambda: {"qty": 0.0, "revenue": 0.0})
    for item_id, values in series.items():
        hist = list(values)
        fc = []
        for day in future_days:
            q = max(0.0, float(model.predict([_features(hist, day)])[0]))
            fc.append(q)
            hist.append(q)
        price = items[item_id]["price"]
        for day, q in zip(future_days, fc):
            totals[day.date().isoformat()]["qty"] += q
            totals[day.date().isoformat()]["revenue"] += q * price
        last7 = float(values[-7:].sum())
        next7 = float(sum(fc[:7]))
        out_items.append({
            "menu_item_id": item_id,
            "name": items[item_id]["name"],
            "forecast": [{"date": d.date().isoformat(), "qty": round(q, 1)} for d, q in zip(future_days, fc)],
            "forecast_total": round(sum(fc), 1),
            "last_7_days": round(last7, 1),
            "trend_pct": round((next7 - last7) / last7 * 100, 1) if last7 else None,
            "expected_revenue": round(sum(fc) * price, 0),
        })
    out_items.sort(key=lambda r: r["forecast_total"], reverse=True)
    history_tail = [{"date": d.date().isoformat(), "qty": float(sales.loc[d].sum())} for d in days[-28:]]
    revenue_hist = {r["day"]: r["revenue"] for r in db.rows(
        """SELECT date(created_at) AS day, SUM(subtotal - discount) AS revenue FROM orders
           WHERE status != 'cancelled' AND date(created_at) >= ? GROUP BY day""",
        (days[-28].date().isoformat(),))}
    for h in history_tail:
        h["revenue"] = round(revenue_hist.get(h["date"], 0.0), 0)
    result = {
        "ready": True,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "horizon": horizon,
        "metrics": metrics,
        "items": out_items,
        "history": history_tail,
        "daily_totals": [{"date": d, "qty": round(v["qty"], 1), "revenue": round(v["revenue"], 0)}
                         for d, v in sorted(totals.items())],
    }
    _cache.set(key, result)
    _last[horizon] = (time.time(), date.today().isoformat(), result)
    return result


def inventory_plan(horizon=7, safety_factor=1.2):
    """Turn item forecasts into ingredient usage, days of cover and reorder suggestions."""
    fc = train_and_forecast(horizon)
    usage = defaultdict(float)
    if fc["ready"]:
        for item in fc["items"]:
            for r in db.rows("SELECT ingredient_id, quantity FROM recipe_items WHERE menu_item_id = ?",
                             (item["menu_item_id"],)):
                usage[r["ingredient_id"]] += r["quantity"] * item["forecast_total"]
    plan = []
    for ing in db.rows("SELECT * FROM ingredients ORDER BY name"):
        need = usage.get(ing["id"], 0.0)
        daily = need / horizon if horizon else 0
        cover = round(ing["stock_qty"] / daily, 1) if daily > 0 else None
        reorder = max(0.0, need * safety_factor + ing["reorder_level"] - ing["stock_qty"])
        if cover is not None and cover < 2:
            risk = "critical"
        elif cover is not None and cover < horizon or ing["stock_qty"] <= ing["reorder_level"]:
            risk = "warning"
        else:
            risk = "ok"
        plan.append({
            "ingredient_id": ing["id"], "name": ing["name"], "unit": ing["unit"],
            "stock_qty": round(ing["stock_qty"], 2), "reorder_level": ing["reorder_level"],
            "forecast_usage": round(need, 2), "days_of_cover": cover,
            "suggested_order_qty": round(reorder, 1), "estimated_cost": round(reorder * ing["unit_cost"], 0),
            "risk": risk, "supplier": ing["supplier"],
        })
    order = {"critical": 0, "warning": 1, "ok": 2}
    plan.sort(key=lambda p: (order[p["risk"]], p["days_of_cover"] if p["days_of_cover"] is not None else 1e9))
    return {"ready": fc["ready"], "horizon": horizon, "items": plan,
            "total_estimated_cost": round(sum(p["estimated_cost"] for p in plan), 0)}
