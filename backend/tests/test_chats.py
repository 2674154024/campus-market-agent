from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import auth_headers, create_item, register_user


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


def test_chat_thread_start_send_and_list(client: TestClient) -> None:
    seller, seller_headers = make_student(client, "seller")
    buyer, buyer_headers = make_student(client, "buyer")
    _, outsider_headers = make_student(client, "outsider")
    item = create_item(client, seller_headers, category_id(client))

    own_item = client.post(
        "/api/chats/threads",
        headers=seller_headers,
        json={"item_id": item["id"]},
    )
    assert own_item.status_code == 400
    assert own_item.json()["error"]["code"] == "CHAT_SELF_ITEM"

    started = client.post(
        "/api/chats/threads",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    )
    assert started.status_code == 200, started.text
    thread = started.json()["data"]
    thread_id = thread["id"]
    assert thread["buyer"]["id"] == buyer["id"]
    assert thread["seller"]["id"] == seller["id"]
    assert thread["counterpart"]["id"] == seller["id"]
    assert thread["messages"] == []

    repeated = client.post(
        "/api/chats/threads",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    )
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["data"]["id"] == thread_id

    first = client.post(
        f"/api/chats/threads/{thread_id}/messages",
        headers=buyer_headers,
        json={"content": "  你好，键盘还在吗？  "},
    )
    assert first.status_code == 201, first.text
    assert first.json()["data"]["content"] == "你好，键盘还在吗？"
    assert first.json()["data"]["sender"]["id"] == buyer["id"]

    seller_view = client.get(
        f"/api/chats/threads/{thread_id}", headers=seller_headers
    )
    assert seller_view.status_code == 200, seller_view.text
    assert seller_view.json()["data"]["counterpart"]["id"] == buyer["id"]
    assert [message["content"] for message in seller_view.json()["data"]["messages"]] == [
        "你好，键盘还在吗？"
    ]

    reply = client.post(
        f"/api/chats/threads/{thread_id}/messages",
        headers=seller_headers,
        json={"content": "还在，今晚可以面交。"},
    )
    assert reply.status_code == 201, reply.text

    listed = client.get("/api/chats/threads", headers=buyer_headers)
    assert listed.status_code == 200, listed.text
    threads = listed.json()["data"]
    assert len(threads) == 1
    assert threads[0]["id"] == thread_id
    assert threads[0]["last_message"]["content"] == "还在，今晚可以面交。"

    assert (
        client.get(f"/api/chats/threads/{thread_id}", headers=outsider_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/chats/threads/{thread_id}/messages",
            headers=outsider_headers,
            json={"content": "可以便宜点吗？"},
        ).status_code
        == 404
    )


def test_chat_message_rejects_blank_content(client: TestClient) -> None:
    seller, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    item = create_item(client, seller_headers, category_id(client))
    thread = client.post(
        "/api/chats/threads",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    ).json()["data"]

    response = client.post(
        f"/api/chats/threads/{thread['id']}/messages",
        headers=buyer_headers,
        json={"content": "   "},
    )
    assert response.status_code == 422


def test_chat_image_message_updates_unread_and_read_state(
    client: TestClient,
) -> None:
    seller, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    item = create_item(client, seller_headers, category_id(client))
    thread = client.post(
        "/api/chats/threads",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    ).json()["data"]
    thread_id = thread["id"]

    image_url = "/uploads/images/buyer-1.png"
    first = client.post(
        f"/api/chats/threads/{thread_id}/messages",
        headers=buyer_headers,
        json={"content": "", "image_urls": [image_url]},
    )
    assert first.status_code == 201, first.text
    assert first.json()["data"]["content"] == ""
    assert first.json()["data"]["image_urls"] == [image_url]

    buyer_threads = client.get("/api/chats/threads", headers=buyer_headers)
    assert buyer_threads.json()["data"][0]["unread_count"] == 0
    seller_threads = client.get("/api/chats/threads", headers=seller_headers)
    assert seller_threads.json()["data"][0]["unread_count"] == 1

    summary = client.get(
        "/api/notifications/summary", headers=seller_headers
    ).json()["data"]
    assert summary["chat_unread_total"] == 1
    assert summary["chat_threads"][0]["thread_id"] == thread_id
    assert summary["chat_threads"][0]["last_content"] == "[图片]"

    marked = client.post(
        f"/api/chats/threads/{thread_id}/read", headers=seller_headers
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["data"]["unread_count"] == 0
    summary_after_read = client.get(
        "/api/notifications/summary", headers=seller_headers
    ).json()["data"]
    assert summary_after_read["chat_unread_total"] == 0

    reply = client.post(
        f"/api/chats/threads/{thread_id}/messages",
        headers=seller_headers,
        json={
            "content": "还在，可以今晚面交。",
            "image_urls": ["/uploads/images/seller-1.png"],
        },
    )
    assert reply.status_code == 201, reply.text
    assert reply.json()["data"]["image_urls"] == ["/uploads/images/seller-1.png"]

    seller_after_reply = client.get(
        "/api/notifications/summary", headers=seller_headers
    ).json()["data"]
    buyer_after_reply = client.get(
        "/api/notifications/summary", headers=buyer_headers
    ).json()["data"]
    assert seller_after_reply["chat_unread_total"] == 0
    assert buyer_after_reply["chat_unread_total"] == 1


def test_chat_message_image_validation(client: TestClient) -> None:
    seller, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    item = create_item(client, seller_headers, category_id(client))
    thread_id = client.post(
        "/api/chats/threads",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    ).json()["data"]["id"]

    invalid_payloads = [
        {"content": "   ", "image_urls": []},
        {"content": "", "image_urls": ["https://example.com/a.png"]},
        {
            "content": "",
            "image_urls": [f"/uploads/images/{index}.png" for index in range(4)],
        },
    ]
    for payload in invalid_payloads:
        response = client.post(
            f"/api/chats/threads/{thread_id}/messages",
            headers=buyer_headers,
            json=payload,
        )
        assert response.status_code == 422, payload

    accepted = client.post(
        f"/api/chats/threads/{thread_id}/messages",
        headers=buyer_headers,
        json={
            "content": "",
            "image_urls": [f"/uploads/images/{index}.png" for index in range(3)],
        },
    )
    assert accepted.status_code == 201, accepted.text
    assert len(accepted.json()["data"]["image_urls"]) == 3


def test_admin_can_trade_as_buyer(client: TestClient, admin_factory) -> None:
    _, seller_headers = make_student(client, "seller")
    admin_headers = admin_factory()
    item = create_item(client, seller_headers, category_id(client))

    created = client.post(
        "/api/orders",
        headers=admin_headers,
        json={"item_id": item["id"]},
    )
    assert created.status_code == 201, created.text
    order_id = created.json()["data"]["id"]
    assert created.json()["data"]["allowed_actions"] == ["cancel"]

    accepted = client.post(
        f"/api/orders/{order_id}/actions",
        headers=seller_headers,
        json={"action": "accept"},
    )
    assert accepted.status_code == 200, accepted.text

    detail = client.get(f"/api/orders/{order_id}", headers=admin_headers)
    assert detail.status_code == 200, detail.text
    assert "complete" in detail.json()["data"]["allowed_actions"]
    assert "cancel" in detail.json()["data"]["allowed_actions"]

    completed = client.post(
        f"/api/orders/{order_id}/actions",
        headers=admin_headers,
        json={"action": "complete"},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["data"]["status"] == "completed"
