def place(client, headers, items):
    return client.post("/orders", json={"items": items}, headers=headers)


def stock_of(client, product_id):
    return client.get(f"/products/{product_id}").get_json()["stock"]


def test_order_total_and_stock_deduction(client, auth_headers, make_product):
    widget = make_product(sku="W-1", price_cents=2199, stock=8)
    gizmo = make_product(sku="G-1", price_cents=1000, stock=5)
    resp = place(
        client,
        auth_headers(),
        [{"product_id": widget["id"], "quantity": 2}, {"product_id": gizmo["id"], "quantity": 1}],
    )
    assert resp.status_code == 201
    assert resp.get_json()["total_cents"] == 5398
    assert stock_of(client, widget["id"]) == 6
    assert stock_of(client, gizmo["id"]) == 4


def test_insufficient_stock_changes_nothing(client, auth_headers, make_product):
    widget = make_product(sku="W-1", stock=8)
    gizmo = make_product(sku="G-1", stock=5)
    resp = place(
        client,
        auth_headers(),
        [{"product_id": widget["id"], "quantity": 1}, {"product_id": gizmo["id"], "quantity": 999}],
    )
    assert resp.status_code == 409
    assert stock_of(client, widget["id"]) == 8
    assert stock_of(client, gizmo["id"]) == 5


def test_order_keeps_price_from_order_time(client, auth_headers, make_product):
    headers = auth_headers()
    widget = make_product(sku="W-1", price_cents=1000, stock=5)
    order_id = place(client, headers, [{"product_id": widget["id"], "quantity": 1}]).get_json()["id"]
    client.put(
        f"/products/{widget['id']}",
        json={"name": "Widget", "sku": "W-1", "price_cents": 9999, "stock": 4},
        headers=headers,
    )
    order = client.get(f"/orders/{order_id}", headers=headers).get_json()
    assert order["items"][0]["unit_price_cents"] == 1000
    assert order["total_cents"] == 1000


def test_cancel_restores_stock_only_once(client, auth_headers, make_product):
    headers = auth_headers()
    widget = make_product(sku="W-1", stock=8)
    order_id = place(client, headers, [{"product_id": widget["id"], "quantity": 2}]).get_json()["id"]
    assert stock_of(client, widget["id"]) == 6

    first = client.patch(f"/orders/{order_id}/status", json={"status": "cancelled"}, headers=headers)
    assert first.status_code == 200
    assert stock_of(client, widget["id"]) == 8

    second = client.patch(f"/orders/{order_id}/status", json={"status": "cancelled"}, headers=headers)
    assert second.status_code == 409
    assert stock_of(client, widget["id"]) == 8


def test_users_cannot_see_or_cancel_each_others_orders(client, auth_headers, make_product):
    alice = auth_headers("alice")
    bob = auth_headers("bob-user")
    widget = make_product(sku="W-1", stock=8)
    order_id = place(client, alice, [{"product_id": widget["id"], "quantity": 1}]).get_json()["id"]
    assert client.get(f"/orders/{order_id}", headers=bob).status_code == 404
    assert client.patch(f"/orders/{order_id}/status", json={"status": "cancelled"}, headers=bob).status_code == 404
    assert client.get("/orders", headers=bob).get_json() == []


def test_product_with_orders_cannot_be_deleted(client, auth_headers, make_product):
    headers = auth_headers()
    widget = make_product(sku="W-1", stock=8)
    place(client, headers, [{"product_id": widget["id"], "quantity": 1}])
    assert client.delete(f"/products/{widget['id']}", headers=headers).status_code == 409