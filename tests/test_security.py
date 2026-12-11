def test_security_headers(client):
    res = client.get("/api/health")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in res.headers["Content-Security-Policy"]


def test_sql_injection_in_search_is_harmless(client, auth):
    h = auth("manager")
    res = client.get("/api/orders?q=' OR 1=1; DROP TABLE orders; --", headers=h)
    assert res.status_code == 200 and res.json["total"] == 0
    assert client.get("/api/orders", headers=h).json["total"] > 0


def test_unknown_api_route_is_json_404(client):
    res = client.get("/api/does-not-exist")
    assert res.status_code == 404 and res.json["error"]["code"] == "not_found"


def test_malformed_json(client, auth):
    res = client.post("/api/orders", data="{bad", content_type="application/json", headers=auth("waiter"))
    assert res.status_code == 400


def test_spa_served(client):
    res = client.get("/")
    assert res.status_code == 200 and b"Lazeez" in res.data


def test_audit_log_records_actions(client, auth):
    client.post("/api/tables", json={"number": 77, "capacity": 4}, headers=auth("manager"))
    logs = client.get("/api/audit-logs?entity=table", headers=auth("admin")).json["items"]
    assert logs and logs[0]["action"] == "create"


def test_public_site_and_real_photos(client):
    site = client.get("/api/site").json
    assert site["photos"]["hero"].startswith("/photos/")
    assert len(site["credits"]) >= 25
    menu = client.get("/api/menu").json["items"]
    assert all(m["image_url"] and m["image_url"].startswith("/photos/") for m in menu)
    # every dish has its own photo, and the hero photo is not reused by any dish
    urls = [m["image_url"] for m in menu]
    assert len(set(urls)) == len(urls)
    hero_file = site["photos"]["hero"].rsplit("/", 1)[1]
    assert all(hero_file not in u for u in urls)


def test_static_files_are_gzipped_and_cached(client):
    res = client.get("/js/app.js", headers={"Accept-Encoding": "gzip"})
    assert res.headers["Content-Encoding"] == "gzip"
    import gzip
    assert b"import" in gzip.decompress(res.data)
    assert "stale-while-revalidate" in res.headers["Cache-Control"]
    assert client.get("/").headers["Cache-Control"] == "no-cache"


def test_demo_accounts_can_be_switched_off(app, client):
    from app import db as dbm
    from app.seed import disable_demo_accounts
    with app.app_context():
        disable_demo_accounts(dbm.get_db())
    # sample staff and customers can no longer sign in; the admin still can
    res = client.post("/api/auth/login", json={"email": "waiter@restolux.pk", "password": "Waiter@123"})
    assert res.status_code in (401, 403)
    res = client.post("/api/auth/login", json={"email": "customer@restolux.pk", "password": "Customer@123"})
    assert res.status_code in (401, 403)
    assert client.post("/api/auth/login", json={"email": "admin@restolux.pk", "password": "Admin@123"}).status_code == 200
    # public reviews only come from active accounts, so sample reviews disappear
    pub = client.get("/api/reviews/public").json
    assert pub["items"] == [] and pub["stats"]["count"] == 0
