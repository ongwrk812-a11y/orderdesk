import pytest

VALID = {"name": "Widget", "sku": "W-1", "price_cents": 1999, "stock": 10}


def test_create_and_get_product(client, auth_headers):
    resp = client.post("/products", json=VALID, headers=auth_headers())
    assert resp.status_code == 201
    pid = resp.get_json()["id"]
    got = client.get(f"/products/{pid}")
    assert got.status_code == 200
    assert got.get_json()["sku"] == "W-1"


def test_duplicate_sku_returns_409(client, auth_headers):
    headers = auth_headers()
    assert client.post("/products", json=VALID, headers=headers).status_code == 201
    assert client.post("/products", json=VALID, headers=headers).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"sku": None},
        {"price_cents": -5},
        {"price_cents": 9.5},
        {"stock": True},
        {"stock": -1},
    ],
)
def test_invalid_product_returns_400(client, auth_headers, changes):
    payload = {**VALID, **changes}
    resp = client.post("/products", json=payload, headers=auth_headers())
    assert resp.status_code == 400


def test_write_endpoints_require_login_but_reads_are_public(client):
    assert client.get("/products").status_code == 200
    assert client.post("/products", json=VALID).status_code == 401
    assert client.put("/products/1", json=VALID).status_code == 401
    assert client.delete("/products/1").status_code == 401


def test_update_and_delete_product(client, auth_headers, make_product):
    headers = auth_headers()
    pid = make_product(sku="U-1")["id"]
    resp = client.put(f"/products/{pid}", json={**VALID, "sku": "U-1", "price_cents": 2500}, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["price_cents"] == 2500
    assert client.delete(f"/products/{pid}", headers=headers).status_code == 204
    assert client.get(f"/products/{pid}").status_code == 404


def test_unknown_product_returns_404(client):
    assert client.get("/products/9999").status_code == 404