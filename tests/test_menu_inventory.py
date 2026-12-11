def _ingredient_id(client, h, name):
    return next(i["id"] for i in client.get("/api/inventory", headers=h).json["items"] if i["name"] == name)


def test_category_and_item_crud_with_recipe(client, auth):
    h = auth("manager")
    cat = client.post("/api/categories", json={"name": "Specials"}, headers=h)
    assert cat.status_code == 201
    chicken = _ingredient_id(client, h, "Chicken")
    item = client.post("/api/menu", json={"category_id": cat.json["id"], "name": "Chicken Handi", "price": 1450,
                                          "recipe": [{"ingredient_id": chicken, "quantity": 0.4}]}, headers=h)
    assert item.status_code == 201
    assert item.json["recipe"][0]["quantity"] == 0.4
    upd = client.patch(f"/api/menu/{item.json['id']}", json={"price": 1500}, headers=h)
    assert upd.json["price"] == 1500
    assert client.delete(f"/api/categories/{cat.json['id']}", headers=h).status_code == 409  # has items
    assert client.delete(f"/api/menu/{item.json['id']}", headers=h).status_code == 200
    assert client.get(f"/api/menu/{item.json['id']}").status_code == 404
    assert client.delete(f"/api/categories/{cat.json['id']}", headers=h).status_code == 200


def test_menu_validation(client, auth):
    h = auth("manager")
    res = client.post("/api/menu", json={"category_id": 1, "name": "X", "price": -5}, headers=h)
    assert res.status_code == 422
    assert {"name", "price"} <= set(res.json["error"]["details"])
    res = client.post("/api/menu", json={"category_id": 1, "name": "Bad image", "price": 5,
                                         "image_url": "javascript:alert(1)"}, headers=h)
    assert res.status_code == 422 and "image_url" in res.json["error"]["details"]


def test_stock_adjustments(client, auth):
    h = auth("manager")
    ing = client.post("/api/inventory", json={"name": "Saffron", "unit": "g", "stock_qty": 10, "reorder_level": 5,
                                              "unit_cost": 90}, headers=h).json
    res = client.post(f"/api/inventory/{ing['id']}/adjust", json={"change_qty": 15, "reason": "purchase"}, headers=h)
    assert res.json["stock_qty"] == 25
    res = client.post(f"/api/inventory/{ing['id']}/adjust", json={"change_qty": 3, "reason": "waste"}, headers=h)
    assert res.json["stock_qty"] == 22  # waste is always a reduction
    res = client.post(f"/api/inventory/{ing['id']}/adjust", json={"change_qty": -100, "reason": "adjustment"}, headers=h)
    assert res.status_code == 409
    moves = client.get(f"/api/inventory/movements?ingredient_id={ing['id']}", headers=h).json
    assert moves["total"] == 3  # opening + purchase + waste


def test_chef_cannot_record_purchase(client, auth):
    ing = _ingredient_id(client, auth("manager"), "Onions")
    res = client.post(f"/api/inventory/{ing}/adjust", json={"change_qty": 5, "reason": "purchase"}, headers=auth("chef"))
    assert res.status_code == 403


def test_cannot_delete_ingredient_used_in_recipe(client, auth):
    h = auth("manager")
    res = client.delete(f"/api/inventory/{_ingredient_id(client, h, 'Chicken')}", headers=h)
    assert res.status_code == 409
