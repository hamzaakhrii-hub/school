from conftest import first_table, menu_item


def _stock(client, h, name):
    return next(i["stock_qty"] for i in client.get("/api/inventory", headers=h).json["items"] if i["name"] == name)


def test_full_dine_in_flow(client, auth):
    waiter, chef, mgr = auth("waiter"), auth("chef"), auth("manager")
    table = first_table(client, waiter)
    biryani = menu_item(client, "Chicken Biryani")
    rice_before = _stock(client, mgr, "Basmati Rice")

    res = client.post("/api/orders", json={"order_type": "dine_in", "table_id": table["id"],
                                           "items": [{"menu_item_id": biryani["id"], "quantity": 2}]}, headers=waiter)
    assert res.status_code == 201
    order = res.json
    assert order["subtotal"] == 1300 and order["tax"] == 208 and order["total"] == 1508
    assert next(t for t in client.get("/api/tables", headers=waiter).json["items"] if t["id"] == table["id"])["status"] == "occupied"

    # waiter cannot start cooking; chef can, which deducts stock
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "preparing"}, headers=waiter).status_code == 403
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "preparing"}, headers=chef).status_code == 200
    assert abs(_stock(client, mgr, "Basmati Rice") - (rice_before - 0.4)) < 1e-6
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "ready"}, headers=chef).status_code == 200
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "served"}, headers=waiter).status_code == 200
    # completing without payment is refused
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "completed"}, headers=waiter).status_code == 409
    paid = client.post(f"/api/orders/{order['id']}/pay", json={"payment_method": "cash", "amount_received": 2000},
                       headers=waiter)
    assert paid.status_code == 200
    assert paid.json["status"] == "completed" and paid.json["payment_status"] == "paid"
    assert paid.json["change_due"] == 492
    assert next(t for t in client.get("/api/tables", headers=waiter).json["items"] if t["id"] == table["id"])["status"] == "cleaning"
    inv = client.get(f"/api/orders/{order['id']}/invoice", headers=waiter).json
    assert inv["order"]["order_number"] == order["order_number"]


def test_invalid_transition(client, auth):
    item = menu_item(client, "Roti")
    order = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
                        headers=auth("waiter")).json
    res = client.patch(f"/api/orders/{order['id']}/status", json={"status": "served"}, headers=auth("manager"))
    assert res.status_code == 409


def test_customer_online_order_privacy_and_cancel(client, auth):
    cust = auth("customer")
    item = menu_item(client, "Zinger Burger")
    assert client.post("/api/orders", json={"order_type": "dine_in", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
                       headers=cust).status_code == 422
    assert client.post("/api/orders", json={"order_type": "delivery", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
                       headers=cust).status_code == 422  # address required
    order = client.post("/api/orders", json={"order_type": "delivery", "delivery_address": "DHA Phase 5, Lahore",
                                             "items": [{"menu_item_id": item["id"], "quantity": 1}]}, headers=cust).json
    # another customer cannot see it
    other = client.post("/api/auth/register", json={"name": "Other Guest", "email": "o@example.com", "password": "Secret123"}).json
    assert client.get(f"/api/orders/{order['id']}", headers={"Authorization": f"Bearer {other['token']}"}).status_code == 404
    mine = client.get("/api/orders", headers=cust).json["items"]
    assert all(o["customer_name"] == mine[0]["customer_name"] for o in mine)
    assert client.patch(f"/api/orders/{order['id']}/status", json={"status": "cancelled"}, headers=cust).status_code == 200


def test_unavailable_item_and_insufficient_stock(client, auth):
    mgr = auth("manager")
    kheer = menu_item(client, "Kheer")
    client.patch(f"/api/menu/{kheer['id']}", json={"is_available": False}, headers=mgr)
    res = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": kheer["id"], "quantity": 1}]},
                      headers=auth("waiter"))
    assert res.status_code == 409
    mutton = menu_item(client, "Mutton Karahi")  # seeded with low mutton stock
    res = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": mutton["id"], "quantity": 50}]},
                      headers=auth("waiter"))
    assert res.status_code == 409 and "Not enough stock" in res.json["error"]["message"]


def test_discount_limits(client, auth):
    item = menu_item(client, "Seekh Kebab")
    order = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": item["id"], "quantity": 1}]},
                        headers=auth("waiter")).json
    assert client.post(f"/api/orders/{order['id']}/pay", json={"payment_method": "card", "discount_percent": 25},
                       headers=auth("waiter")).status_code == 403
    res = client.post(f"/api/orders/{order['id']}/pay", json={"payment_method": "card", "discount_percent": 25},
                      headers=auth("manager"))
    assert res.status_code == 200
    assert res.json["discount"] == 212.5 and res.json["total"] == round((850 - 212.5) * 1.16, 2)


def test_add_and_remove_items(client, auth):
    w = auth("waiter")
    roti, raita = menu_item(client, "Roti"), menu_item(client, "Raita")
    order = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": roti["id"], "quantity": 2}]},
                        headers=w).json
    order = client.post(f"/api/orders/{order['id']}/items", json={"items": [{"menu_item_id": raita["id"], "quantity": 1}]},
                        headers=w).json
    assert len(order["items"]) == 2 and order["subtotal"] == 200
    line = order["items"][0]["id"]
    order = client.delete(f"/api/orders/{order['id']}/items/{line}", headers=w).json
    assert order["subtotal"] == 120


def test_order_validation(client, auth):
    res = client.post("/api/orders", json={"order_type": "takeaway", "items": []}, headers=auth("waiter"))
    assert res.status_code == 422
    res = client.post("/api/orders", json={"order_type": "takeaway", "items": [{"menu_item_id": 1, "quantity": 0}]},
                      headers=auth("waiter"))
    assert res.status_code == 422
