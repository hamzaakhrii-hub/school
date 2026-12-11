"""Customer segmentation with RFM features and K-Means clustering.

Recency (days since last order), Frequency (orders) and Monetary (total spend) are
log-transformed and standardised, then clustered with K-Means. Clusters are named by
ranking their centroids on a composite RFM score.
"""
from datetime import datetime

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from .. import db
from . import TTLCache

SEGMENTS = [
    ("Champions", "Recent, frequent, high spenders", "Reward with loyalty perks and early access to new dishes"),
    ("Loyal Regulars", "Order often at moderate spend", "Offer combo deals to raise average order value"),
    ("Needs Attention", "Visits and spend are slowing down", "Send a we-miss-you offer on their favourite dishes"),
    ("At Risk", "Have not ordered for a long time", "Win-back campaign with a personalised discount"),
]


_cache = TTLCache(900)


def segment_customers(k=4):
    version = db.scalar("SELECT COALESCE(MAX(id), 0) || '-' || COUNT(*) FROM orders")
    if (cached := _cache.get((version, k))) is not None:
        return cached
    result = _segment(k)
    _cache.set((version, k), result)
    return result


def _segment(k):
    data = db.rows(
        """SELECT u.id, u.name, u.email, COUNT(o.id) AS frequency, SUM(o.total) AS monetary,
                  MAX(o.created_at) AS last_order
           FROM users u JOIN orders o ON o.customer_id = u.id
           WHERE u.role = 'customer' AND o.status != 'cancelled' AND o.payment_status = 'paid'
           GROUP BY u.id""")
    if len(data) < k * 2:
        return {"ready": False, "message": "Need more customers with paid orders to segment.",
                "segments": [], "customers": []}
    now = datetime.now()
    for d in data:
        d["recency"] = (now - datetime.fromisoformat(d["last_order"])).days
    X = np.array([[d["recency"], d["frequency"], d["monetary"]] for d in data], dtype=float)
    Xs = StandardScaler().fit_transform(np.log1p(X))
    km = KMeans(n_clusters=k, n_init=10, random_state=42, algorithm="lloyd").fit(Xs)
    centroids = km.cluster_centers_
    composite = -centroids[:, 0] + centroids[:, 1] + centroids[:, 2]
    # Most-lapsed cluster is "At Risk"; the rest are ranked by composite score.
    at_risk = int(np.argmax(centroids[:, 0]))
    others = [c for c in np.argsort(-composite) if c != at_risk]
    names = {int(c): SEGMENTS[i] for i, c in enumerate(others[:3])}
    names[at_risk] = SEGMENTS[3]
    segments = []
    for c in range(k):
        members = [d for d, lbl in zip(data, km.labels_) if lbl == c]
        name, desc, action = names[c]
        segments.append({
            "segment": name, "description": desc, "suggested_action": action, "customers": len(members),
            "avg_recency_days": round(float(np.mean([m["recency"] for m in members])), 1),
            "avg_orders": round(float(np.mean([m["frequency"] for m in members])), 1),
            "avg_spend": round(float(np.mean([m["monetary"] for m in members])), 0),
            "revenue_share_pct": round(sum(m["monetary"] for m in members) / sum(d["monetary"] for d in data) * 100, 1),
        })
    order = [s[0] for s in SEGMENTS]
    segments.sort(key=lambda s: order.index(s["segment"]))
    customers = [{"id": d["id"], "name": d["name"], "email": d["email"], "recency_days": d["recency"],
                  "orders": d["frequency"], "spend": round(d["monetary"], 0),
                  "segment": names[int(lbl)][0]} for d, lbl in zip(data, km.labels_)]
    customers.sort(key=lambda c: -c["spend"])
    return {"ready": True, "model": "K-Means (k=4) on log-scaled RFM",
            "silhouette": round(float(silhouette_score(Xs, km.labels_)), 3),
            "segments": segments, "customers": customers}
