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


def test_order_chat_images_and_notification_read_state(
    client: TestClient,
) -> None:
    seller, seller_headers = make_student(client, "seller")
    buyer, buyer_headers = make_student(client, "buyer")
    item = create_item(client, seller_headers, category_id(client))
    order = client.post(
        "/api/orders",
        headers=buyer_headers,
        json={"item_id": item["id"]},
    ).json()["data"]
    order_id = order["id"]
    image_url = "/uploads/images/order-1.png"

    sent = client.post(
        f"/api/orders/{order_id}/messages",
        headers=buyer_headers,
        json={"content": "", "image_urls": [image_url]},
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["data"]["content"] == ""
    assert sent.json()["data"]["image_urls"] == [image_url]

    detail = client.get(f"/api/orders/{order_id}", headers=buyer_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["messages"][0]["image_urls"] == [image_url]

    seller_summary = client.get(
        "/api/notifications/summary", headers=seller_headers
    ).json()["data"]
    buyer_summary = client.get(
        "/api/notifications/summary", headers=buyer_headers
    ).json()["data"]
    assert seller_summary["order_unread_total"] == 1
    assert seller_summary["order_conversations"][0]["order_id"] == order_id
    assert seller_summary["order_conversations"][0]["item_title"] == item["title"]
    assert seller_summary["order_conversations"][0]["counterpart_name"] == "buyer"
    assert seller_summary["order_conversations"][0]["last_content"] == "[图片]"
    assert buyer_summary["order_unread_total"] == 0

    marked = client.post(
        f"/api/orders/{order_id}/messages/read", headers=seller_headers
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["data"]["unread_count"] == 0
    after_read = client.get(
        "/api/notifications/summary", headers=seller_headers
    ).json()["data"]
    assert after_read["order_unread_total"] == 0
