from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from campus_market_backend.core.config import settings
from campus_market_backend.services import matching_service
from tests.helpers import auth_headers, create_demand, create_item, register_user


def get_category_id(client: TestClient, name: str = "数码电子") -> int:
    categories = client.get("/api/categories").json()["data"]
    return next(category["id"] for category in categories if category["name"] == name)


def create_student(client: TestClient, username: str) -> tuple[dict[str, Any], dict[str, str]]:
    user = register_user(
        client,
        username=username,
        email=f"{username}@campus.edu.cn",
    )
    return user, auth_headers(user["access_token"])


def keyboard_demand(
    client: TestClient,
    headers: dict[str, str],
    category_id: int,
    **overrides,
) -> dict[str, Any]:
    payload = {
        "title": "求购一把机械键盘",
        "description": "宿舍使用，希望成色好、功能正常，可当面验货。",
        "preferred_brand": "罗技",
        "specification": "87键",
        "condition": "good",
        "budget_min": 500,
        "budget_max": 800,
        "quantity": 1,
        "location": "东区宿舍",
        "acceptable_time": "周末下午",
        "tags": ["键盘", "外设"],
    }
    payload.update(overrides)
    return create_demand(client, headers, category_id, **payload)


def keyboard_item(
    client: TestClient,
    headers: dict[str, str],
    category_id: int,
    **overrides,
) -> dict[str, Any]:
    payload = {
        "title": "罗技87键机械键盘",
        "description": "自用机械键盘，青轴手感，功能完好，支持当面试用。",
        "price": 600,
        "condition": "like_new",
        "brand": "罗技",
        "specification": "87键",
        "location": "东区宿舍",
        "available_time": "周末下午",
        "tags": ["键盘", "外设"],
    }
    payload.update(overrides)
    return create_item(client, headers, category_id, **payload)


def create_two_candidate_scenario(
    client: TestClient,
) -> tuple[dict[str, str], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """创建一个需求与两件同分类同预算的在售商品，便于测试排序与重排。"""
    category_id = get_category_id(client)
    _, buyer_headers = create_student(client, "match_buyer")
    _, seller_a_headers = create_student(client, "seller_a")
    _, seller_b_headers = create_student(client, "seller_b")
    demand = keyboard_demand(client, buyer_headers, category_id)
    item_a = keyboard_item(client, seller_a_headers, category_id)
    item_b = keyboard_item(
        client,
        seller_b_headers,
        category_id,
        title="成色一般的104键键盘",
        price=790,
        condition="fair",
        brand="其他品牌",
        specification="104键",
        location="西区食堂",
        available_time="工作日上午",
        tags=["数码"],
    )
    return buyer_headers, demand, item_a, item_b


def test_match_demand_applies_hard_filters_and_explains(client: TestClient) -> None:
    category_id = get_category_id(client)
    other_category_id = get_category_id(client, "图书教材")
    _, buyer_headers = create_student(client, "filter_buyer")
    _, seller_headers = create_student(client, "filter_seller")

    demand = keyboard_demand(client, buyer_headers, category_id)

    # 买家自己的商品不参与匹配。
    keyboard_item(
        client,
        buyer_headers,
        category_id,
        title="买家自己的机械键盘",
        price=600,
    )
    # 唯一符合条件的商品。
    eligible = keyboard_item(client, seller_headers, category_id)
    # 以下商品应被硬过滤：价格过高、价格过低、分类不同、已下架。
    keyboard_item(client, seller_headers, category_id, title="超预算机械键盘", price=900)
    keyboard_item(client, seller_headers, category_id, title="低于预算机械键盘", price=400)
    keyboard_item(client, seller_headers, other_category_id, title="二手教材", price=600)
    offline = keyboard_item(client, seller_headers, category_id, title="已下架机械键盘")
    offline_update = client.patch(
        f"/api/items/{offline['id']}",
        headers=seller_headers,
        json={"status": "offline"},
    )
    assert offline_update.status_code == 200, offline_update.text

    response = client.get(
        f"/api/matches/demands/{demand['id']}",
        headers=buyer_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert [match["item"]["id"] for match in data["matches"]] == [eligible["id"]]
    assert data["total_candidates"] == 1
    assert data["recall_count"] == 1
    assert data["ranking_mode"] == "rule"
    assert data["embedding_provider"] == "hash"
    assert data["vector_engine"] == "memory"
    assert any("未配置大模型 API" in warning for warning in data["warnings"])

    match = data["matches"][0]
    assert match["rank"] == 1
    assert 0 <= match["score"] <= 100
    assert match["breakdown"]["price"] == 1.0
    assert match["breakdown"]["condition"] == 1.0
    assert match["breakdown"]["attributes"] == 1.0
    assert match["breakdown"]["location"] == 1.0
    assert match["breakdown"]["time"] == 1.0

    reason_text = " ".join(match["reasons"])
    for expected in (
        "分类一致：数码电子",
        "价格",
        "成色高于要求",
        "品牌匹配",
        "规格匹配",
        "标签重合",
        "交易地点匹配",
        "可交易时间匹配",
    ):
        assert expected in reason_text


def test_match_item_filters_and_returns_demands(client: TestClient) -> None:
    category_id = get_category_id(client)
    other_category_id = get_category_id(client, "图书教材")
    _, seller_headers = create_student(client, "reverse_seller")
    _, buyer_headers = create_student(client, "reverse_buyer")

    item = keyboard_item(client, seller_headers, category_id)
    eligible = keyboard_demand(client, buyer_headers, category_id)

    # 已关闭的需求不参与匹配。
    closed = keyboard_demand(client, buyer_headers, category_id, title="已关闭的求购")
    closed_update = client.patch(
        f"/api/demands/{closed['id']}",
        headers=buyer_headers,
        json={"status": "closed"},
    )
    assert closed_update.status_code == 200, closed_update.text

    # 卖家自己的需求、预算不覆盖商品价格的需求、其他分类的需求都应被排除。
    keyboard_demand(client, seller_headers, category_id, title="卖家自己的求购")
    keyboard_demand(
        client,
        buyer_headers,
        category_id,
        title="预算不覆盖商品的求购",
        budget_min=100,
        budget_max=200,
    )
    keyboard_demand(client, buyer_headers, other_category_id, title="其他分类的求购")

    response = client.get(
        f"/api/matches/items/{item['id']}",
        headers=seller_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["item"]["id"] == item["id"]
    assert [match["demand"]["id"] for match in data["matches"]] == [eligible["id"]]
    assert data["total_candidates"] == 1
    assert data["ranking_mode"] == "rule"

    match = data["matches"][0]
    assert match["demand"]["status"] == "open"
    assert 0 <= match["score"] <= 100
    reason_text = " ".join(match["reasons"])
    for expected in ("分类一致：数码电子", "价格", "成色高于要求", "品牌匹配", "规格匹配"):
        assert expected in reason_text


def test_match_requires_owner_or_admin(
    client: TestClient,
    admin_factory,
) -> None:
    category_id = get_category_id(client)
    _, owner_headers = create_student(client, "acl_owner")
    _, other_headers = create_student(client, "acl_other")
    demand = keyboard_demand(client, owner_headers, category_id)
    item = keyboard_item(client, owner_headers, category_id)

    admin_headers = admin_factory()
    urls = (
        f"/api/matches/demands/{demand['id']}",
        f"/api/matches/items/{item['id']}",
    )
    for url in urls:
        assert client.get(url).status_code == 401
        forbidden = client.get(url, headers=other_headers)
        assert forbidden.status_code == 403, forbidden.text
        assert forbidden.json()["error"]["code"] == "MATCH_FORBIDDEN"
        assert client.get(url, headers=owner_headers).status_code == 200
        assert client.get(url, headers=admin_headers).status_code == 200

    assert client.get("/api/matches/demands/99999", headers=owner_headers).status_code == 404
    assert client.get("/api/matches/items/99999", headers=owner_headers).status_code == 404


def test_match_without_candidates_returns_actionable_warning(client: TestClient) -> None:
    category_id = get_category_id(client)
    _, buyer_headers = create_student(client, "empty_buyer")
    _, seller_headers = create_student(client, "empty_seller")
    demand = keyboard_demand(
        client,
        buyer_headers,
        category_id,
        budget_min=10,
        budget_max=20,
    )
    item = keyboard_item(client, seller_headers, category_id, price=600)

    demand_response = client.get(
        f"/api/matches/demands/{demand['id']}",
        headers=buyer_headers,
    )
    assert demand_response.status_code == 200, demand_response.text
    demand_data = demand_response.json()["data"]
    assert demand_data["matches"] == []
    assert demand_data["total_candidates"] == 0
    assert demand_data["recall_count"] == 0
    assert any("没有其他用户" in warning for warning in demand_data["warnings"])

    item_response = client.get(
        f"/api/matches/items/{item['id']}",
        headers=seller_headers,
    )
    assert item_response.status_code == 200, item_response.text
    item_data = item_response.json()["data"]
    assert item_data["matches"] == []
    assert item_data["total_candidates"] == 0
    assert any("没有其他用户" in warning for warning in item_data["warnings"])


def test_llm_rerank_can_override_rule_order(client: TestClient, monkeypatch) -> None:
    buyer_headers, demand, item_a, item_b = create_two_candidate_scenario(client)
    url = f"/api/matches/demands/{demand['id']}"

    baseline = client.get(url, headers=buyer_headers)
    assert baseline.status_code == 200, baseline.text
    baseline_data = baseline.json()["data"]
    rule_order = [match["item"]["id"] for match in baseline_data["matches"]]
    assert set(rule_order) == {item_a["id"], item_b["id"]}

    reversed_order = list(reversed(rule_order))
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    calls: dict[str, Any] = {}

    def fake_rerank(
        target_kind: str,
        target: dict[str, Any],
        candidates: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        calls["target_kind"] = target_kind
        calls["candidate_ids"] = [candidate["id"] for candidate in candidates]
        return [
            {
                "id": item_id,
                "score": 90 - index * 5,
                "reason": f"LLM 推荐 {item_id}",
            }
            for index, item_id in enumerate(reversed_order)
        ]

    monkeypatch.setattr(matching_service, "_rerank_with_llm", fake_rerank)

    response = client.get(url, headers=buyer_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["ranking_mode"] == "llm"
    assert [match["item"]["id"] for match in data["matches"]] == reversed_order
    assert data["matches"][0]["score"] == 90.0
    assert data["matches"][0]["reasons"][0] == f"LLM 推荐 {reversed_order[0]}"
    assert calls["target_kind"] == "demand"
    assert set(calls["candidate_ids"]) == {item_a["id"], item_b["id"]}


def test_llm_rerank_failure_falls_back_to_rule_order(
    client: TestClient,
    monkeypatch,
) -> None:
    buyer_headers, demand, _, _ = create_two_candidate_scenario(client)
    url = f"/api/matches/demands/{demand['id']}"

    baseline = client.get(url, headers=buyer_headers)
    assert baseline.status_code == 200, baseline.text
    rule_order = [match["item"]["id"] for match in baseline.json()["data"]["matches"]]

    monkeypatch.setattr(settings, "llm_api_key", "test-key")

    def failing_rerank(*_args, **_kwargs):
        raise RuntimeError("模型服务不可用")

    monkeypatch.setattr(matching_service, "_rerank_with_llm", failing_rerank)

    response = client.get(url, headers=buyer_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["ranking_mode"] == "rule"
    assert [match["item"]["id"] for match in data["matches"]] == rule_order
    assert any("大模型重排失败" in warning for warning in data["warnings"])
