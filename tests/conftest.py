import os

import pytest
from sqlalchemy.engine import make_url

from app import create_app, db

TEST_SECRET = "test-secret-key-for-pytest-only-0123456789"


@pytest.fixture()
def app():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set (see .env.example)", returncode=2)
    # 保险：测试会清空所有表，库名必须以 _test 结尾，防止误清开发库
    if not make_url(url).database.endswith("_test"):
        pytest.exit("refusing to run: test database name must end with _test", returncode=2)

    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": url,
            "SECRET_KEY": TEST_SECRET,
        }
    )
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_headers(client):
    def make(username="alice", password="test-pass-1234"):
        client.post("/auth/register", json={"username": username, "password": password})
        resp = client.post("/auth/login", json={"username": username, "password": password})
        token = resp.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return make


@pytest.fixture()
def make_product(client, auth_headers):
    headers = auth_headers("product-admin")

    def make(sku="W-100", name="Widget", price_cents=1000, stock=10):
        resp = client.post(
            "/products",
            json={"name": name, "sku": sku, "price_cents": price_cents, "stock": stock},
            headers=headers,
        )
        assert resp.status_code == 201
        return resp.get_json()

    return make