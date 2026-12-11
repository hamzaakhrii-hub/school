import jwt


def test_register_creates_customer_and_ignores_role(client):
    res = client.post("/api/auth/register", json={"name": "Test User", "email": "new@example.com",
                                                   "password": "Secret123", "role": "admin"})
    assert res.status_code == 201
    assert res.json["user"]["role"] == "customer"
    assert "password_hash" not in res.json["user"]


def test_register_validation(client):
    res = client.post("/api/auth/register", json={"name": "A", "email": "bad", "password": "short"})
    assert res.status_code == 422
    assert set(res.json["error"]["details"]) >= {"name", "email"}
    res = client.post("/api/auth/register", json={"name": "Abc", "email": "x@example.com", "password": "onlyletters"})
    assert res.status_code == 422 and "password" in res.json["error"]["details"]


def test_register_duplicate_email(client):
    res = client.post("/api/auth/register", json={"name": "Dup", "email": "CUSTOMER@restolux.pk", "password": "Secret123"})
    assert res.status_code == 409


def test_login_and_me(client, auth):
    res = client.get("/api/auth/me", headers=auth("manager"))
    assert res.status_code == 200 and res.json["user"]["role"] == "manager"


def test_login_wrong_password_and_throttle(client):
    for _ in range(3):
        assert client.post("/api/auth/login", json={"email": "admin@restolux.pk", "password": "nope"}).status_code == 401
    res = client.post("/api/auth/login", json={"email": "admin@restolux.pk", "password": "Admin@123"})
    assert res.status_code == 429


def test_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/orders").status_code == 401


def test_rejects_forged_token(client, app):
    forged = jwt.encode({"sub": "1", "role": "admin"}, "a-completely-different-secret-key-0123456789", algorithm="HS256")
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


def test_deactivated_user_is_locked_out(client, auth):
    waiter_headers = auth("waiter")
    users = client.get("/api/users?role=waiter&q=waiter@", headers=auth("admin")).json["items"]
    uid = users[0]["id"]
    assert client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=auth("admin")).status_code == 200
    assert client.get("/api/auth/me", headers=waiter_headers).status_code == 401
    res = client.post("/api/auth/login", json={"email": "waiter@restolux.pk", "password": "Waiter@123"})
    assert res.status_code == 403


def test_change_password(client, auth):
    h = auth("chef")
    bad = client.post("/api/auth/change-password", json={"current_password": "x", "new_password": "NewPass123"}, headers=h)
    assert bad.status_code == 422
    ok = client.post("/api/auth/change-password", json={"current_password": "Chef@123", "new_password": "NewPass123"}, headers=h)
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"email": "chef@restolux.pk", "password": "NewPass123"}).status_code == 200
