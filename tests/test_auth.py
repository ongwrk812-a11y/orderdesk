from datetime import datetime, timedelta, timezone

import jwt


def test_register_does_not_leak_password_fields(client):
    resp = client.post("/auth/register", json={"username": "alice", "password": "test-pass-1234"})
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["username"] == "alice"
    assert "password" not in body and "password_hash" not in body


def test_duplicate_username_returns_409(client):
    payload = {"username": "alice", "password": "test-pass-1234"}
    assert client.post("/auth/register", json=payload).status_code == 201
    assert client.post("/auth/register", json=payload).status_code == 409


def test_short_password_returns_400(client):
    resp = client.post("/auth/register", json={"username": "bob", "password": "short"})
    assert resp.status_code == 400


def test_wrong_password_and_unknown_user_give_same_error(client):
    client.post("/auth/register", json={"username": "alice", "password": "test-pass-1234"})
    wrong = client.post("/auth/login", json={"username": "alice", "password": "wrong-pass-1"})
    unknown = client.post("/auth/login", json={"username": "nobody", "password": "test-pass-1234"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_me_requires_a_valid_token(client, auth_headers):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
    resp = client.get("/auth/me", headers=auth_headers())
    assert resp.status_code == 200
    assert resp.get_json()["username"] == "alice"


def test_expired_token_is_rejected(app, client):
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": "1", "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)},
        app.config["SECRET_KEY"],
        algorithm="HS256",
    )
    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    assert resp.get_json()["error"] == "token expired"