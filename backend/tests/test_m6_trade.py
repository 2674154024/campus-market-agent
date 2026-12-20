from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import auth_headers, create_demand, create_item, register_user


def category_id(client: TestClient) -> int:
    return client.get("/api/categories").json()["data"][0]["id"]


def make_student(client: TestClient, name: str) -> tuple[dict, dict[str, str]]:
    data = register_user(
        client,
        username=name,
        email=f"{name}@example.com",
        nickname=name,
    )
    return data["user"], auth_headers(data["access_token"])


def test_order_complete_review_message_and_credit_flow(client: TestClient) -> None:
    seller, seller_headers = make_student(client, "seller")
    buyer, buyer_headers = make_student(client, "buyer")
    _, other_headers = make_student(client, "other")
    cat_id = category_id(client)
    item = create_item(client, seller_headers, cat_id, price=100, quantity=1)
    item_id = item["id"]

    created = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item_id, "remark": "今晚自提"},
    )
    assert created.status_code == 201, created.text
    order = created.json()["data"]
    order_id = order["id"]
    assert order["status"] == "pending"
    assert order["total_amount"] == 100
    assert order["conversation_id"]
    assert {"id", "order_no", "status", "allowed_actions"} <= set(order)
    assert "cancel" in order["allowed_actions"]

    detail = client.get(f"/api/orders/{order_id}", headers=buyer_headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["buyer"]["id"] == buyer["id"]
    assert client.get(f"/api/orders/{order_id}", headers=other_headers).status_code == 404

    forbidden_accept = client.post(
        f"/api/orders/{order_id}/actions",
        headers=buyer_headers,
        json={"action": "accept"},
    )
    assert forbidden_accept.status_code == 403

    accepted = client.post(
        f"/api/orders/{order_id}/actions",
        headers=seller_headers,
        json={"action": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["data"]["status"] == "accepted"
    item_after_accept = client.get(
        f"/api/items/{item_id}", headers=seller_headers
    ).json()["data"]
    assert item_after_accept["quantity"] == 0
    assert item_after_accept["status"] == "offline"
    assert client.get(f"/api/items/{item_id}").status_code == 404

    completed = client.post(
        f"/api/orders/{order_id}/actions",
        headers=buyer_headers,
        json={"action": "complete"},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["data"]["status"] == "completed"
    assert completed.json()["data"]["completed_at"] is not None

    buyer_credit = client.get("/api/credits/me", headers=buyer_headers).json()["data"]
    seller_credit = client.get(f"/api/credits/{seller['id']}").json()["data"]
    assert buyer_credit["score"] == 102
    assert buyer_credit["completed_orders"] == 1
    assert buyer_credit["level"] == "信用优秀"
    assert seller_credit["score"] == 102
    assert seller_credit["completed_orders"] == 1

    buyer_review = client.post(
        f"/api/reviews/orders/{order_id}",
        headers=buyer_headers,
        json={"rating": 5, "content": "成色与描述一致"},
    )
    assert buyer_review.status_code == 201, buyer_review.text
    assert buyer_review.json()["data"]["reviewee"]["id"] == seller["id"]
    seller_review = client.post(
        f"/api/reviews/orders/{order_id}",
        headers=seller_headers,
        json={"rating": 4, "content": "交易顺利"},
    )
    assert seller_review.status_code == 201, seller_review.text
    duplicate = client.post(
        f"/api/reviews/orders/{order_id}",
        headers=buyer_headers,
        json={"rating": 1},
    )
    assert duplicate.status_code == 409
    outsider_review = client.post(
        f"/api/reviews/orders/{order_id}",
        headers=other_headers,
        json={"rating": 5},
    )
    assert outsider_review.status_code == 403

    seller_reviews = client.get(f"/api/reviews/users/{seller['id']}").json()["data"]
    assert seller_reviews["average_rating"] == 5.0
    assert seller_reviews["items"][0]["reviewer"]["id"] == buyer["id"]
    buyer_credit = client.get("/api/credits/me", headers=buyer_headers).json()["data"]
    seller_credit = client.get(f"/api/credits/{seller['id']}").json()["data"]
    assert buyer_credit["score"] == 104
    assert buyer_credit["reviews_received"] == 1
    assert seller_credit["score"] == 106
    assert seller_credit["average_rating"] == 5.0
    assert len(buyer_credit["logs"]) == 2

    sent = client.post(
        f"/api/orders/{order_id}/messages",
        headers=buyer_headers,
        json={"content": "你好，可以今晚自提吗？"},
    )
    assert sent.status_code == 201, sent.text
    assert client.post(
        f"/api/orders/{order_id}/messages",
        headers=seller_headers,
        json={"content": "可以，六点后方便。"},
    ).status_code == 201
    outsider_send = client.post(
        f"/api/orders/{order_id}/messages",
        headers=other_headers,
        json={"content": "我也想买"},
    )
    assert outsider_send.status_code == 403
    messages = client.get(
        f"/api/orders/{order_id}/messages", headers=buyer_headers
    ).json()["data"]
    assert [message["content"] for message in messages] == [
        "你好，可以今晚自提吗？",
        "可以，六点后方便。",
    ]

    purchase_history = client.get(
        "/api/orders?role=buyer&status=completed", headers=buyer_headers
    ).json()["data"]
    assert purchase_history["items"][0]["id"] == order_id
    sale_history = client.get(
        "/api/orders?role=seller&status=completed", headers=seller_headers
    ).json()["data"]
    assert sale_history["items"][0]["id"] == order_id
    assert (
        client.get("/api/orders", headers=other_headers).json()["data"]["pagination"]["total"]
        == 0
    )


def test_order_stock_restore_and_cancel_or_reject(client: TestClient) -> None:
    _, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    cat_id = category_id(client)
    item = create_item(client, seller_headers, cat_id, quantity=2)
    item_id = item["id"]

    self_order = client.post(
        "/api/orders",
        headers=seller_headers,
        json={"item_id": item_id},
    )
    assert self_order.status_code == 400
    assert self_order.json()["error"]["code"] == "ORDER_SELF_ITEM"

    first = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item_id, "quantity": 1},
    )
    assert first.status_code == 201, first.text
    order_id = first.json()["data"]["id"]
    duplicate = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item_id, "quantity": 1},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "ORDER_DUPLICATE"

    assert client.post(
        f"/api/orders/{order_id}/actions",
        headers=seller_headers,
        json={"action": "accept"},
    ).status_code == 200
    stock_after_accept = client.get(
        f"/api/items/{item_id}", headers=seller_headers
    ).json()["data"]
    assert stock_after_accept["quantity"] == 1
    assert stock_after_accept["status"] == "active"

    canceled = client.post(
        f"/api/orders/{order_id}/actions",
        headers=buyer_headers,
        json={"action": "cancel", "reason": "临时有事"},
    )
    assert canceled.status_code == 200, canceled.text
    assert canceled.json()["data"]["status"] == "canceled"
    stock_after_cancel = client.get(
        f"/api/items/{item_id}", headers=seller_headers
    ).json()["data"]
    assert stock_after_cancel["quantity"] == 2
    assert stock_after_cancel["status"] == "active"

    buyer_credit = client.get("/api/credits/me", headers=buyer_headers).json()["data"]
    assert buyer_credit["canceled_orders"] == 1
    assert buyer_credit["score"] == 100
    assert buyer_credit["logs"][0]["delta"] == 0

    second = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item_id, "quantity": 1},
    )
    assert second.status_code == 201, second.text
    second_id = second.json()["data"]["id"]
    rejected = client.post(
        f"/api/orders/{second_id}/actions",
        headers=seller_headers,
        json={"action": "reject", "reason": "不方便交易"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["data"]["status"] == "rejected"
    assert rejected.json()["data"]["cancel_reason"] == "不方便交易"
    assert (
        client.get(f"/api/items/{item_id}", headers=seller_headers)
        .json()["data"]["quantity"]
        == 2
    )


def test_order_supports_linking_own_demand(client: TestClient) -> None:
    _, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    cat_id = category_id(client)
    item = create_item(client, seller_headers, cat_id)
    demand = create_demand(client, buyer_headers, cat_id)
    response = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item["id"], "demand_id": demand["id"]},
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["demand"]["id"] == demand["id"]
