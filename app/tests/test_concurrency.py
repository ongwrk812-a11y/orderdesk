import threading


def test_concurrent_orders_never_oversell(app, client, auth_headers, make_product):
    product = make_product(sku="HOT-1", stock=5)
    headers = auth_headers("buyer")

    workers = 10
    barrier = threading.Barrier(workers)  # 让所有线程同时出发
    results = []
    lock = threading.Lock()

    def buy():
        thread_client = app.test_client()
        barrier.wait()
        try:
            resp = thread_client.post(
                "/orders",
                json={"items": [{"product_id": product["id"], "quantity": 1}]},
                headers=headers,
            )
            outcome = resp.status_code
        except Exception as exc:  # 出现异常也要记下来，方便看失败原因
            outcome = repr(exc)
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=buy) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(map(str, results)) == sorted(["201"] * 5 + ["409"] * 5)
    assert client.get(f"/products/{product['id']}").get_json()["stock"] == 0