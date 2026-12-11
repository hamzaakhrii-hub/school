"""AI/ML endpoints: forecasting, inventory planning, recommendations, sentiment, segmentation, insights."""
from flask import Blueprint, request

from .. import db
from ..ml import forecast, recommender, segmentation, sentiment
from ..security import MANAGEMENT, STAFF, ApiError, auth_required, body, optional_user, validate

bp = Blueprint("ai", __name__)


def _int_arg(name, default, lo, hi):
    try:
        v = int(request.args.get(name, default))
    except ValueError:
        raise ApiError(400, f"{name} must be an integer")
    return max(lo, min(hi, v))


@bp.get("/ai/forecast")
@auth_required(*MANAGEMENT)
def demand_forecast():
    return forecast.train_and_forecast(_int_arg("days", 7, 1, 14))


@bp.get("/ai/inventory-plan")
@auth_required(*MANAGEMENT, "chef")
def inventory_plan():
    return forecast.inventory_plan(_int_arg("days", 7, 1, 14))


@bp.get("/ai/recommendations")
def recommendations():
    cart = request.args.get("cart", "")
    ids = []
    for part in filter(None, cart.split(",")):
        if not part.strip().isdigit():
            raise ApiError(400, "cart must be a comma-separated list of item ids")
        ids.append(int(part))
    k = _int_arg("k", 4, 1, 12)
    if ids:
        return {"type": "cart", "items": recommender.for_cart(ids[:30], k)}
    user = optional_user()
    if user and user["role"] == "customer":
        return {"type": "personal", **recommender.for_customer(user["id"], k)}
    return {"type": "popular", "items": recommender.popular(k)}


@bp.get("/ai/associations")
@auth_required(*MANAGEMENT)
def associations():
    return recommender.association_rules()


@bp.post("/ai/sentiment")
@auth_required(*STAFF)
def analyze_text():
    data = validate(body(), {"text": {"type": str, "required": True, "maxlen": 1000}})
    return sentiment.analyze(data["text"])


@bp.get("/ai/sentiment/summary")
@auth_required(*MANAGEMENT)
def sentiment_summary():
    import json
    from collections import Counter
    aspect_counts = {}
    for r in db.rows("SELECT aspects FROM reviews WHERE aspects IS NOT NULL AND created_at >= date('now','localtime','-90 days')"):
        for a in json.loads(r["aspects"]):
            aspect_counts.setdefault(a["aspect"], Counter())[a["sentiment"]] += 1
    trend = db.rows("""SELECT strftime('%Y-%W', created_at) AS week, MIN(date(created_at)) AS week_start,
                              ROUND(AVG(sentiment_score), 3) AS avg_score, ROUND(AVG(rating), 2) AS avg_rating,
                              COUNT(*) AS reviews
                       FROM reviews WHERE created_at >= date('now','localtime','-90 days')
                       GROUP BY week ORDER BY week""")
    agreement = db.row("""SELECT COUNT(*) AS n,
                SUM(CASE WHEN (rating >= 4 AND sentiment_label = 'positive') OR (rating <= 2 AND sentiment_label = 'negative')
                              OR (rating = 3 AND sentiment_label = 'neutral') THEN 1 ELSE 0 END) AS agree
            FROM reviews""")
    return {
        "model": sentiment.model_info(),
        "rating_agreement_pct": round(agreement["agree"] / agreement["n"] * 100, 1) if agreement["n"] else None,
        "aspects": [{"aspect": a, "positive": c.get("positive", 0), "neutral": c.get("neutral", 0),
                     "negative": c.get("negative", 0)} for a, c in sorted(aspect_counts.items())],
        "weekly": trend,
    }


@bp.get("/ai/segments")
@auth_required(*MANAGEMENT)
def segments():
    return segmentation.segment_customers()


@bp.get("/ai/insights")
@auth_required(*MANAGEMENT)
def insights():
    """Plain-language insights assembled from the ML outputs for the dashboard."""
    out = []
    fc = forecast.train_and_forecast(7)
    if fc["ready"]:
        rising = sorted([i for i in fc["items"] if i["trend_pct"] is not None and i["last_7_days"] >= 10],
                        key=lambda i: i["trend_pct"], reverse=True)
        if rising and rising[0]["trend_pct"] > 5:
            i = rising[0]
            out.append({"type": "demand", "level": "info",
                        "title": f"{i['name']} demand rising",
                        "text": f"Forecast shows about {i['forecast_total']:.0f} portions next week "
                                f"({i['trend_pct']:+.0f}% vs last week). Prep extra in advance."})
        busiest = max(fc["daily_totals"], key=lambda d: d["revenue"], default=None)
        if busiest:
            out.append({"type": "demand", "level": "info", "title": f"Busiest day ahead: {busiest['date']}",
                        "text": f"Expected revenue about Rs {busiest['revenue']:,.0f}. Schedule extra staff."})
    plan = forecast.inventory_plan(7)
    critical = [p for p in plan["items"] if p["risk"] == "critical"]
    if critical:
        out.append({"type": "inventory", "level": "danger",
                    "title": f"{len(critical)} ingredient(s) may run out within 2 days",
                    "text": ", ".join(f"{p['name']} ({p['days_of_cover']} days left)" for p in critical[:4])})
    summary = sentiment_summary()
    worst = max(summary["aspects"], key=lambda a: a["negative"] / max(1, a["positive"] + a["neutral"] + a["negative"]),
                default=None)
    if worst and worst["negative"] >= 3:
        total = worst["positive"] + worst["neutral"] + worst["negative"]
        out.append({"type": "sentiment", "level": "warning",
                    "title": f"Watch {worst['aspect']} feedback",
                    "text": f"{worst['negative']} of {total} recent mentions of {worst['aspect']} were negative."})
    seg = segmentation.segment_customers()
    if seg["ready"]:
        risk = next((s for s in seg["segments"] if s["segment"] == "At Risk"), None)
        if risk and risk["customers"]:
            out.append({"type": "customers", "level": "warning",
                        "title": f"{risk['customers']} customers at risk of churning",
                        "text": f"They have not ordered in about {risk['avg_recency_days']:.0f} days. "
                                f"{risk['suggested_action']}."})
    rules = recommender.association_rules(limit=1)["rules"]
    if rules:
        r = rules[0]
        out.append({"type": "menu", "level": "success", "title": "Combo opportunity",
                    "text": f"{r['confidence'] * 100:.0f}% of orders with {r['if_item']} also include "
                            f"{r['then_item']} (lift {r['lift']}). Try a combo deal."})
    return {"items": out}
