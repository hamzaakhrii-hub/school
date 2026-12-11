import pytest

from conftest import menu_item


@pytest.mark.parametrize("path", ["/api/users", "/api/analytics/summary", "/api/inventory", "/api/ai/forecast",
                                  "/api/audit-logs", "/api/orders/kitchen"])
def test_customer_blocked_from_staff_areas(client, auth, path):
    assert client.get(path, headers=auth("customer")).status_code == 403


def test_waiter_cannot_manage_menu(client, auth):
    res = client.post("/api/menu", json={"category_id": 1, "name": "Hack", "price": 1}, headers=auth("waiter"))
    assert res.status_code == 403


def test_chef_can_only_toggle_availability(client, auth):
    item = menu_item(client, "Kheer")
    h = auth("chef")
    assert client.patch(f"/api/menu/{item['id']}", json={"price": 1}, headers=h).status_code == 403
    res = client.patch(f"/api/menu/{item['id']}", json={"is_available": False}, headers=h)
    assert res.status_code == 200 and res.json["is_available"] == 0


def test_manager_cannot_create_users(client, auth):
    res = client.post("/api/users", json={"name": "X Y", "email": "x@y.pk", "role": "admin", "password": "Secret123"},
                      headers=auth("manager"))
    assert res.status_code == 403


def test_admin_cannot_demote_self(client, auth):
    me = client.get("/api/auth/me", headers=auth("admin")).json["user"]
    res = client.patch(f"/api/users/{me['id']}", json={"role": "waiter"}, headers=auth("admin"))
    assert res.status_code == 409
