import shutil

import pytest

from app import create_app
from app.config import TestConfig
from app.security import throttle


@pytest.fixture(scope="session")
def template_db(tmp_path_factory):
    """Build and seed one database per test session; each test gets a fresh copy."""
    path = tmp_path_factory.mktemp("db") / "template.db"
    create_app(TestConfig, DATABASE_PATH=str(path))
    return path


@pytest.fixture()
def app(template_db, tmp_path):
    path = tmp_path / "test.db"
    shutil.copy(template_db, path)
    throttle._fails.clear()
    return create_app(TestConfig, DATABASE_PATH=str(path))


@pytest.fixture()
def client(app):
    return app.test_client()


ACCOUNTS = {
    "admin": ("admin@restolux.pk", "Admin@123"),
    "manager": ("manager@restolux.pk", "Manager@123"),
    "waiter": ("waiter@restolux.pk", "Waiter@123"),
    "chef": ("chef@restolux.pk", "Chef@123"),
    "customer": ("customer@restolux.pk", "Customer@123"),
}


@pytest.fixture()
def auth(client):
    """auth('waiter') -> headers dict for that demo account."""
    cache = {}

    def _headers(role):
        if role not in cache:
            email, pwd = ACCOUNTS[role]
            res = client.post("/api/auth/login", json={"email": email, "password": pwd})
            assert res.status_code == 200, res.json
            cache[role] = {"Authorization": f"Bearer {res.json['token']}"}
        return cache[role]
    return _headers


def first_table(client, headers, status="available"):
    return next(t for t in client.get("/api/tables", headers=headers).json["items"] if t["status"] == status)


def menu_item(client, name):
    return next(m for m in client.get("/api/menu").json["items"] if m["name"] == name)
