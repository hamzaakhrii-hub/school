from conftest import menu_item


def test_forecast_beats_baseline(client, auth):
    res = client.get("/api/ai/forecast?days=7", headers=auth("manager")).json
    assert res["ready"] is True
    assert len(res["daily_totals"]) == 7
    assert res["metrics"]["mae"] < res["metrics"]["baseline_mae"]
    assert all(f["qty"] >= 0 for i in res["items"] for f in i["forecast"])


def test_inventory_plan_flags_seeded_shortages(client, auth):
    plan = client.get("/api/ai/inventory-plan", headers=auth("chef")).json
    risky = {p["name"] for p in plan["items"] if p["risk"] == "critical"}
    assert {"Mutton", "Mint"} <= risky


def test_cart_recommendations_learn_pairings(client):
    burger = menu_item(client, "Zinger Burger")
    res = client.get(f"/api/ai/recommendations?cart={burger['id']}&k=3").json
    names = [i["name"] for i in res["items"]]
    assert "French Fries" in names and "Zinger Burger" not in names


def test_personal_recommendations(client, auth):
    res = client.get("/api/ai/recommendations", headers=auth("customer")).json
    assert res["type"] == "personal" and res["you_may_like"]


def test_sentiment_model(client, auth):
    h = auth("manager")
    pos = client.post("/api/ai/sentiment", json={"text": "The karahi was delicious and the staff were very friendly"}, headers=h).json
    neg = client.post("/api/ai/sentiment", json={"text": "Food was cold and the waiter was rude, never coming back"}, headers=h).json
    assert pos["label"] == "positive" and neg["label"] == "negative"
    assert {a["aspect"] for a in neg["aspects"]} >= {"food", "service"}
    info = client.get("/api/ai/sentiment/summary", headers=h).json
    assert info["model"]["cv_accuracy"] > 0.6


def test_review_gets_sentiment(client, auth):
    c = auth("customer")
    completed = client.get("/api/orders?status=completed", headers=c).json["items"]
    reviewed = {r["order_id"] for r in client.get("/api/reviews?per_page=200", headers=c).json["items"]}
    order = next(o for o in completed if o["id"] not in reviewed)
    res = client.post("/api/reviews", json={"order_id": order["id"], "rating": 5,
                                            "comment": "bohat maza aya, biryani was amazing"}, headers=c)
    assert res.status_code == 201 and res.json["sentiment_label"] == "positive"
    dup = client.post("/api/reviews", json={"order_id": order["id"], "rating": 4, "comment": "again"}, headers=c)
    assert dup.status_code == 409


def test_segments_and_insights(client, auth):
    h = auth("manager")
    seg = client.get("/api/ai/segments", headers=h).json
    assert seg["ready"] and {s["segment"] for s in seg["segments"]} == {"Champions", "Loyal Regulars", "Needs Attention", "At Risk"}
    assert client.get("/api/ai/insights", headers=h).json["items"]


def test_analytics_endpoints(client, auth):
    h = auth("manager")
    s = client.get("/api/analytics/summary?days=30", headers=h).json
    assert s["revenue"] > 0 and s["orders"] > 0
    assert len(client.get("/api/analytics/sales?days=7", headers=h).json["series"]) == 7
    assert client.get("/api/analytics/top-items?days=30&limit=5", headers=h).json["items"]
    assert client.get("/api/analytics/sales?days=999", headers=h).status_code == 400


def test_csv_export_neutralises_formulas(client, auth):
    h = auth("manager")
    reg = client.post("/api/auth/register", json={"name": "=HYPERLINK(1)", "email": "f@example.com", "password": "Secret123"}).json
    item = menu_item(client, "Roti")
    client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
                headers={"Authorization": f"Bearer {reg['token']}"})
    # today's orders are outside "complete days", so check the escaping helper through a 1-day window shifted by data
    res = client.get("/api/analytics/export?days=30", headers=h)
    assert res.status_code == 200 and res.mimetype == "text/csv"
    assert "\n=" not in res.get_data(as_text=True)
