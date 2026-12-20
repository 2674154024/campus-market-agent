from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import auth_headers, create_item, register_user


def get_category_id(client: TestClient, name: str = "数码电子") -> int:
    categories = client.get("/api/categories").json()["data"]
    return next(category["id"] for category in categories if category["name"] == name)


def test_categories_are_seeded(client: TestClient) -> None:
    response = client.get("/api/categories")
    assert response.status_code == 200
    categories = response.json()["data"]
    assert len(categories) == 8
    assert categories[0]["name"] == "数码电子"
    assert {"id", "name", "description", "sort_order"} <= set(categories[0])


def test_create_item_requires_auth_and_valid_category(client: TestClient) -> None:
    anonymous = client.post(
        "/api/items",
        json={
            "title": "测试商品",
            "description": "测试描述",
            "category_id": 1,
            "price": 10,
        },
    )
    assert anonymous.status_code == 401

    student = register_user(client)
    headers = auth_headers(student["access_token"])
    bad_category = client.post(
        "/api/items",
        headers=headers,
        json={
            "title": "测试商品",
            "description": "测试描述",
            "category_id": 9999,
            "price": 10,
        },
    )
    assert bad_category.status_code == 400
    assert bad_category.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    bad_image_url = client.post(
        "/api/items",
        headers=headers,
        json={
            "title": "测试商品",
            "description": "测试描述",
            "category_id": get_category_id(client),
            "price": 10,
            "image_urls": ["https://example.com/image.png"],
        },
    )
    assert bad_image_url.status_code == 422
    assert bad_image_url.json()["error"]["code"] == "VALIDATION_ERROR"


def test_item_crud_and_detail(client: TestClient) -> None:
    student = register_user(client)
    headers = auth_headers(student["access_token"])
    category_id = get_category_id(client)
    item = create_item(
        client,
        headers,
        category_id,
        original_price=299,
        brand="Keychron",
        specification="K8",
        available_time="周末下午",
        quantity=2,
    )

    assert item["seller"]["id"] == student["user"]["id"]
    assert item["category"]["id"] == category_id
    assert item["price"] == 199.5
    assert item["original_price"] == 299.0
    assert item["tags"] == ["键盘", "外设"]
    assert item["status"] == "active"

    detail = client.get(f"/api/items/{item['id']}")
    assert detail.status_code == 200
    assert detail.json()["data"]["title"] == "九成新机械键盘"

    mine = client.get("/api/items/mine", headers=headers)
    assert mine.status_code == 200
    assert mine.json()["data"]["pagination"]["total"] == 1

    update = client.patch(
        f"/api/items/{item['id']}",
        headers=headers,
        json={
            "title": "降价机械键盘",
            "price": 159.9,
            "condition": "like_new",
            "tags": ["键盘"],
            "status": "offline",
        },
    )
    assert update.status_code == 200, update.text
    assert update.json()["data"]["title"] == "降价机械键盘"
    assert update.json()["data"]["price"] == 159.9
    assert update.json()["data"]["condition"] == "like_new"
    assert update.json()["data"]["tags"] == ["键盘"]
    assert update.json()["data"]["status"] == "offline"

    public_list = client.get("/api/items")
    assert public_list.status_code == 200
    assert public_list.json()["data"]["pagination"]["total"] == 0


def test_item_update_validation(client: TestClient) -> None:
    student = register_user(client)
    headers = auth_headers(student["access_token"])
    category_id = get_category_id(client)
    item = create_item(client, headers, category_id)

    null_title = client.patch(
        f"/api/items/{item['id']}",
        headers=headers,
        json={"title": None},
    )
    assert null_title.status_code == 422
    assert null_title.json()["error"]["code"] == "VALIDATION_ERROR"

    zero_price = client.patch(
        f"/api/items/{item['id']}",
        headers=headers,
        json={"price": 0},
    )
    assert zero_price.status_code == 422

    bad_category = client.patch(
        f"/api/items/{item['id']}",
        headers=headers,
        json={"category_id": 9999},
    )
    assert bad_category.status_code == 400
    assert bad_category.json()["error"]["code"] == "CATEGORY_NOT_FOUND"


def test_item_filters_search_sort_and_pagination(client: TestClient) -> None:
    alice = register_user(client, username="alice", email="alice@example.com")
    bob = register_user(client, username="bob", email="bob@example.com")
    alice_headers = auth_headers(alice["access_token"])
    bob_headers = auth_headers(bob["access_token"])
    electronics_id = get_category_id(client, "数码电子")
    books_id = get_category_id(client, "图书教材")

    create_item(client, alice_headers, electronics_id, price=199.5)
    create_item(
        client,
        bob_headers,
        electronics_id,
        title="蓝牙耳机",
        description="降噪耳机，配件齐全。",
        price=99,
        condition="fair",
        location="西区宿舍",
        tags=["耳机"],
    )
    create_item(
        client,
        alice_headers,
        books_id,
        title="高等数学教材",
        description="上下册，有少量笔记。",
        price=30,
        condition="good",
        location="图书馆",
        tags=["教材"],
    )

    all_items = client.get("/api/items")
    assert all_items.status_code == 200
    assert all_items.json()["data"]["pagination"]["total"] == 3

    by_category = client.get("/api/items", params={"category_id": books_id})
    assert by_category.json()["data"]["pagination"]["total"] == 1
    assert by_category.json()["data"]["items"][0]["title"] == "高等数学教材"

    by_condition = client.get("/api/items", params={"condition": "fair"})
    assert by_condition.json()["data"]["pagination"]["total"] == 1
    assert by_condition.json()["data"]["items"][0]["title"] == "蓝牙耳机"

    by_price = client.get("/api/items", params={"min_price": 50, "max_price": 190})
    assert by_price.json()["data"]["pagination"]["total"] == 1
    assert by_price.json()["data"]["items"][0]["title"] == "蓝牙耳机"

    by_location = client.get("/api/items", params={"location": "西区"})
    assert by_location.json()["data"]["pagination"]["total"] == 1

    by_keyword = client.get("/api/items", params={"keyword": "教材"})
    assert by_keyword.json()["data"]["pagination"]["total"] == 1

    by_tag = client.get("/api/items", params={"keyword": "外设"})
    assert by_tag.json()["data"]["pagination"]["total"] == 1

    price_asc = client.get("/api/items", params={"sort": "price_asc"})
    prices = [item["price"] for item in price_asc.json()["data"]["items"]]
    assert prices == sorted(prices)

    price_desc = client.get("/api/items", params={"sort": "price_desc"})
    prices_desc = [item["price"] for item in price_desc.json()["data"]["items"]]
    assert prices_desc == sorted(prices_desc, reverse=True)

    paginated = client.get("/api/items", params={"page": 1, "page_size": 2})
    page = paginated.json()["data"]
    assert len(page["items"]) == 2
    assert page["pagination"] == {
        "page": 1,
        "page_size": 2,
        "total": 3,
        "total_pages": 2,
    }

    second_page = client.get("/api/items", params={"page": 2, "page_size": 2})
    assert len(second_page.json()["data"]["items"]) == 1

    invalid_range = client.get(
        "/api/items",
        params={"min_price": 100, "max_price": 10},
    )
    assert invalid_range.status_code == 400
    assert invalid_range.json()["error"]["code"] == "VALIDATION_ERROR"


def test_item_permissions_and_offline_visibility(
    client: TestClient,
    admin_factory,
) -> None:
    owner = register_user(client, username="alice", email="alice@example.com")
    other = register_user(client, username="bob", email="bob@example.com")
    owner_headers = auth_headers(owner["access_token"])
    other_headers = auth_headers(other["access_token"])
    admin_headers = admin_factory()
    category_id = get_category_id(client)
    item = create_item(client, owner_headers, category_id)

    forbidden = client.patch(
        f"/api/items/{item['id']}",
        headers=other_headers,
        json={"title": "抢走的商品"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "ITEM_FORBIDDEN"

    admin_update = client.patch(
        f"/api/items/{item['id']}",
        headers=admin_headers,
        json={"status": "offline"},
    )
    assert admin_update.status_code == 200, admin_update.text
    assert admin_update.json()["data"]["status"] == "offline"

    public_detail = client.get(f"/api/items/{item['id']}")
    assert public_detail.status_code == 404
    assert public_detail.json()["error"]["code"] == "ITEM_NOT_FOUND"

    other_detail = client.get(
        f"/api/items/{item['id']}",
        headers=other_headers,
    )
    assert other_detail.status_code == 404

    owner_detail = client.get(
        f"/api/items/{item['id']}",
        headers=owner_headers,
    )
    assert owner_detail.status_code == 200
    assert owner_detail.json()["data"]["status"] == "offline"

    owner_mine = client.get("/api/items/mine", headers=owner_headers)
    assert owner_mine.json()["data"]["pagination"]["total"] == 1

    active_mine = client.get(
        "/api/items/mine",
        headers=owner_headers,
        params={"status": "active"},
    )
    assert active_mine.json()["data"]["pagination"]["total"] == 0

    public_list = client.get("/api/items")
    assert public_list.json()["data"]["pagination"]["total"] == 0
