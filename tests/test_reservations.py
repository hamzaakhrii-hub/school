from datetime import datetime, timedelta


def _slot(days=2, hour=20):
    return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=0).strftime("%Y-%m-%dT%H:%M")


def test_customer_booking_auto_assigns_and_can_cancel(client, auth):
    c = auth("customer")
    res = client.post("/api/reservations", json={"party_size": 4, "reserved_for": _slot(3, 20)}, headers=c)
    assert res.status_code == 201
    assert res.json["status"] == "pending" and res.json["table_id"]
    rid = res.json["id"]
    assert client.patch(f"/api/reservations/{rid}", json={"status": "confirmed"}, headers=c).status_code == 403
    assert client.patch(f"/api/reservations/{rid}", json={"status": "cancelled"}, headers=c).json["status"] == "cancelled"


def test_staff_booking_conflict_on_same_table(client, auth):
    w = auth("waiter")
    when = _slot(5, 19)
    first = client.post("/api/reservations", json={"customer_name": "Guest A", "phone": "0300-1234567", "party_size": 2,
                                                   "reserved_for": when, "table_id": 1}, headers=w)
    assert first.status_code == 201 and first.json["status"] == "confirmed"
    clash = client.post("/api/reservations", json={"customer_name": "Guest B", "phone": "0300-7654321", "party_size": 2,
                                                   "reserved_for": when, "table_id": 1}, headers=w)
    assert clash.status_code == 409
    auto = client.post("/api/reservations", json={"customer_name": "Guest B", "phone": "0300-7654321", "party_size": 2,
                                                  "reserved_for": when}, headers=w)
    assert auto.status_code == 201 and auto.json["table_id"] != 1


def test_booking_rules(client, auth):
    c = auth("customer")
    past = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT20:00")
    assert client.post("/api/reservations", json={"party_size": 2, "reserved_for": past}, headers=c).status_code == 422
    assert client.post("/api/reservations", json={"party_size": 2, "reserved_for": _slot(2, 4)}, headers=c).status_code == 422
    assert client.post("/api/reservations", json={"party_size": 2, "reserved_for": "not-a-date"}, headers=c).status_code == 422
    assert client.post("/api/reservations", json={"party_size": 99, "reserved_for": _slot()}, headers=c).status_code == 422


def test_invalid_status_transition(client, auth):
    w = auth("waiter")
    r = client.post("/api/reservations", json={"customer_name": "Guest C", "phone": "0300-1111111", "party_size": 2,
                                               "reserved_for": _slot(4, 13)}, headers=w).json
    assert client.patch(f"/api/reservations/{r['id']}", json={"status": "completed"}, headers=w).status_code == 409
