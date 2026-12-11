"""Item-to-item recommendations from order baskets.

Each order is a basket of menu items. Item similarity is the cosine similarity of
their binary basket vectors (co-occurrence / sqrt(count_a * count_b)). Association
rules (support, confidence, lift) are derived from the same co-occurrence counts.
"""
import math
import threading
from collections import Counter, defaultdict
from itertools import combinations

from .. import db
from . import TTLCache

_cache = TTLCache(600)
_lock = threading.Lock()


def _model():
    version = db.scalar("SELECT COALESCE(MAX(id), 0) || '-' || COUNT(*) FROM orders")
    if (cached := _cache.get(version)) is not None:
        return cached
    with _lock:  # build once even when several requests arrive together
        if (cached := _cache.get(version)) is not None:
            return cached
        return _build(version)


def _build(version):
    baskets = defaultdict(set)
    for r in db.rows(
            """SELECT oi.order_id, oi.menu_item_id FROM order_items oi JOIN orders o ON o.id = oi.order_id
               WHERE o.status != 'cancelled' AND oi.menu_item_id IS NOT NULL
                 AND o.created_at >= datetime('now','localtime','-180 days')"""):
        baskets[r["order_id"]].add(r["menu_item_id"])
    counts, pairs = Counter(), Counter()
    for items in baskets.values():
        counts.update(items)
        pairs.update(combinations(sorted(items), 2))
    sim = defaultdict(dict)
    for (a, b), c in pairs.items():
        s = c / math.sqrt(counts[a] * counts[b])
        sim[a][b] = s
        sim[b][a] = s
    model = {"n_baskets": len(baskets), "counts": counts, "pairs": pairs, "sim": sim}
    _cache.set(version, model)
    return model


def _menu():
    return {r["id"]: r for r in db.rows(
        """SELECT m.id, m.name, m.price, m.image_url, m.is_veg, c.name AS category_name
           FROM menu_items m JOIN categories c ON c.id = m.category_id
           WHERE m.is_deleted = 0 AND m.is_available = 1 AND c.is_active = 1""")}


def popular(k=6, exclude=()):
    model, menu = _model(), _menu()
    ranked = [i for i, _ in model["counts"].most_common() if i in menu and i not in exclude]
    ranked += [i for i in menu if i not in ranked and i not in exclude]
    return [{**menu[i], "score": round(model["counts"][i] / max(model["n_baskets"], 1), 3),
             "reason": "Popular right now"} for i in ranked[:k]]


def for_cart(item_ids, k=4):
    model, menu = _model(), _menu()
    cart = set(item_ids)
    scores = defaultdict(float)
    for i in cart:
        for j, s in model["sim"].get(i, {}).items():
            if j not in cart and j in menu:
                scores[j] += s
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
    out = []
    for j, s in ranked:
        partner = max(cart, key=lambda i: model["sim"].get(i, {}).get(j, 0))
        partner_name = menu.get(partner, {}).get("name") or db.scalar(
            "SELECT name FROM menu_items WHERE id = ?", (partner,))
        out.append({**menu[j], "score": round(s, 3), "reason": f"Often ordered with {partner_name}"})
    if len(out) < k:
        out += popular(k - len(out), exclude=cart | {o["id"] for o in out})
    return out


def for_customer(customer_id, k=6):
    menu = _menu()
    history = db.rows(
        """SELECT oi.menu_item_id AS id, SUM(oi.quantity) AS qty FROM order_items oi
           JOIN orders o ON o.id = oi.order_id
           WHERE o.customer_id = ? AND o.status != 'cancelled' AND oi.menu_item_id IS NOT NULL
           GROUP BY oi.menu_item_id ORDER BY qty DESC""", (customer_id,))
    if not history:
        return {"order_again": [], "you_may_like": popular(k), "personalized": False}
    model = _model()
    tried = {h["id"] for h in history}
    order_again = [{**menu[h["id"]], "times_ordered": h["qty"], "reason": "One of your favourites"}
                   for h in history if h["id"] in menu][:4]
    favourites = {o["id"] for o in order_again}
    scores = defaultdict(float)
    for h in history:
        weight = math.log1p(h["qty"])
        for j, s in model["sim"].get(h["id"], {}).items():
            if j not in favourites and j in menu:
                scores[j] += s * weight
    # Prefer dishes the guest has never tried; then less-ordered dishes that pair with favourites.
    ranked = sorted(scores.items(), key=lambda kv: (kv[0] in tried, -kv[1]))[:k]
    may_like = [{**menu[j], "score": round(s, 3),
                 "reason": "Pairs well with your favourites" if j in tried else "Guests with similar taste enjoy this"}
                for j, s in ranked]
    if len(may_like) < k:
        may_like += popular(k - len(may_like), exclude=favourites | {m["id"] for m in may_like})
    return {"order_again": order_again, "you_may_like": may_like, "personalized": True}


def association_rules(min_support=0.01, limit=15):
    model = _model()
    n = max(model["n_baskets"], 1)
    names = {r["id"]: r["name"] for r in db.rows("SELECT id, name FROM menu_items")}
    rules = []
    for (a, b), c in model["pairs"].items():
        support = c / n
        if support < min_support:
            continue
        for x, y in ((a, b), (b, a)):
            confidence = c / model["counts"][x]
            lift = confidence / (model["counts"][y] / n)
            rules.append({"if_item": names.get(x), "then_item": names.get(y), "support": round(support, 3),
                          "confidence": round(confidence, 3), "lift": round(lift, 2), "orders": c})
    rules.sort(key=lambda r: (r["lift"], r["confidence"]), reverse=True)
    return {"baskets": model["n_baskets"], "rules": rules[:limit]}
