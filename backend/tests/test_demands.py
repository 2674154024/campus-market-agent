from __future__ import annotations

import json

from fastapi.testclient import TestClient

from campus_market_backend.core.config import settings
from campus_market_backend.services import demand_parser
from tests.helpers import auth_headers, create_demand, register_user


def get_category_id(client: TestClient, name: str = "数码电子") -> int:
    categories = client.get("/api/categories").json()["data"]
    return next(category["id"] for category in categories if category["name"] == name)


def register_student(client: TestClient, username: str) -> tuple[dict, dict[str, str]]:
    user = register_user(
        client,
        username=username,
        email=f"{username}@campus.edu.cn",
    )
    return user, auth_headers(user["access_token"])


def test_parse_demand_with_rules(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_api_key", "")
    _, headers = register_student(client, "parser_user")

    response = client.post(
        "/api/demands/parse",
        headers=headers,
        json={
            "text": (
                "想求购一台华为手机，九成新，内存256G，预算3000-4000元，"
                "数量1台，在东区宿舍交易，周末下午，标签：手机、华为"
            )
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    draft = data["draft"]

    assert data["parser"] == "rule"
    assert draft["category_name"] == "数码电子"
    assert draft["preferred_brand"] == "华为"
    assert draft["specification"] == "256G"
    assert draft["condition"] == "like_new"
    assert float(draft["budget_min"]) == 3000
    assert float(draft["budget_max"]) == 4000
    assert draft["quantity"] == 1
    assert draft["location"] == "东区宿舍"
    assert draft["acceptable_time"] == "周末下午"
    assert set(draft["tags"]) == {"手机", "华为"}
    assert data["warnings"]
    assert "未配置" in data["warnings"][0]


def test_parse_demand_uses_llm_when_configured(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    llm_result = {
        "title": "求购华为手机",
        "category": "数码电子",
        "preferred_brand": "华为",
        "specification": "Mate 60",
        "condition": "like_new",
        "budget_min": 2500,
        "budget_max": 3500,
        "quantity": 1,
        "location": "图书馆",
        "acceptable_time": "周末",
        "tags": ["手机"],
        "confidence": {"category": 0.95, "budget_max": 0.9},
        "missing_fields": [],
        "follow_up_questions": ["需要什么颜色的？"],
    }
    monkeypatch.setattr(
        demand_parser,
        "_call_llm",
        lambda *_args, **_kwargs: json.dumps(llm_result, ensure_ascii=False),
    )
    _, headers = register_student(client, "llm_user")

    response = client.post(
        "/api/demands/parse",
        headers=headers,
        json={"text": "求购华为 Mate 60 手机，九成新，预算2500到3500元，周末在图书馆交易。"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["parser"] == "llm"
    assert data["draft"]["title"] == "求购华为手机"
    assert data["draft"]["category_name"] == "数码电子"
    assert data["draft"]["specification"] == "Mate 60"
    assert float(data["draft"]["budget_min"]) == 2500
    assert float(data["draft"]["budget_max"]) == 3500
    assert data["confidence"]["category_id"] == 0.95
    assert data["follow_up_questions"] == ["需要什么颜色的？"]
    assert data["warnings"] == []


def test_parse_demand_falls_back_when_llm_fails(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_api_key", "test-key")

    def failing_call(*_args, **_kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(demand_parser, "_call_llm", failing_call)
    _, headers = register_student(client, "fallback_user")

    response = client.post(
        "/api/demands/parse",
        headers=headers,
        json={"text": "求购一本高等数学教材，预算30元，图书馆交易。"},
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]

    assert data["parser"] == "rule"
    assert data["draft"]["category_name"] == "图书教材"
    assert any("智能解析暂时不可用" in warning for warning in data["warnings"])


def test_demand_auth_and_validation(client: TestClient) -> None:
    anonymous_create = client.post(
        "/api/demands",
        json={
            "title": "求购教材",
            "description": "求购一本数学教材。",
            "category_id": 1,
        },
    )
    assert anonymous_create.status_code == 401

    anonymous_parse = client.post(
        "/api/demands/parse",
        json={"text": "求购一本数学教材"},
    )
    assert anonymous_parse.status_code == 401

    _, headers = register_student(client, "validator")
    category_id = get_category_id(client)

    bad_category = client.post(
        "/api/demands",
        headers=headers,
        json={
            "title": "测试需求",
            "description": "测试描述",
            "category_id": 9999,
        },
    )
    assert bad_category.status_code == 400
    assert bad_category.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    bad_range = client.post(
        "/api/demands",
        headers=headers,
        json={
            "title": "测试需求",
            "description": "测试描述",
            "category_id": category_id,
            "budget_min": 2000,
            "budget_max": 1000,
        },
    )
    assert bad_range.status_code == 422
    assert bad_range.json()["error"]["code"] == "VALIDATION_ERROR"

    demand = create_demand(client, headers, category_id)

    null_title = client.patch(
        f"/api/demands/{demand['id']}",
        headers=headers,
        json={"title": None},
    )
    assert null_title.status_code == 422
    assert null_title.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_update_category = client.patch(
        f"/api/demands/{demand['id']}",
        headers=headers,
        json={"category_id": 9999},
    )
    assert bad_update_category.status_code == 400
    assert bad_update_category.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    null_parse_source = client.patch(
        f"/api/demands/{demand['id']}",
        headers=headers,
        json={"parse_source": None},
    )
    assert null_parse_source.status_code == 422


def test_demand_crud(client: TestClient) -> None:
    user, headers = register_student(client, "demand_owner")
    category_id = get_category_id(client)
    demand = create_demand(
        client,
        headers,
        category_id,
        preferred_brand="Apple",
        specification="iPad Air 5",
        tags=["平板", "Apple"],
        parse_source="rule",
        parse_meta={
            "confidence": {"category_id": 0.9, "budget_max": 0.8},
            "missing_fields": ["location"],
            "follow_up_questions": ["希望在哪个校区交易？"],
        },
    )

    assert demand["buyer"]["id"] == user["user"]["id"]
    assert demand["category"]["id"] == category_id
    assert demand["status"] == "open"
    assert demand["parse_source"] == "rule"
    assert demand["parse_meta"]["confidence"]["category_id"] == 0.9
    assert demand["budget_min"] == 500.0
    assert demand["budget_max"] == 800.0

    detail = client.get(f"/api/demands/{demand['id']}")
    assert detail.status_code == 200
    assert detail.json()["data"]["title"] == "求购一台平板电脑"

    mine = client.get("/api/demands/mine", headers=headers)
    assert mine.status_code == 200
    assert mine.json()["data"]["pagination"]["total"] == 1

    update = client.patch(
        f"/api/demands/{demand['id']}",
        headers=headers,
        json={
            "title": "求购二手平板",
            "budget_min": 600,
            "budget_max": 900,
            "tags": ["平板"],
            "status": "closed",
            "parse_source": "manual",
        },
    )
    assert update.status_code == 200, update.text
    updated = update.json()["data"]
    assert updated["title"] == "求购二手平板"
    assert updated["budget_min"] == 600.0
    assert updated["budget_max"] == 900.0
    assert updated["tags"] == ["平板"]
    assert updated["status"] == "closed"
    assert updated["parse_source"] == "manual"

    public_list = client.get("/api/demands")
    assert public_list.status_code == 200
    assert public_list.json()["data"]["pagination"]["total"] == 0

    closed_public_detail = client.get(f"/api/demands/{demand['id']}")
    assert closed_public_detail.status_code == 404
    assert closed_public_detail.json()["error"]["code"] == "DEMAND_NOT_FOUND"

    closed_owner_detail = client.get(
        f"/api/demands/{demand['id']}",
        headers=headers,
    )
    assert closed_owner_detail.status_code == 200
    assert closed_owner_detail.json()["data"]["status"] == "closed"

    closed_mine = client.get(
        "/api/demands/mine",
        headers=headers,
        params={"status": "closed"},
    )
    assert closed_mine.json()["data"]["pagination"]["total"] == 1
    open_mine = client.get(
        "/api/demands/mine",
        headers=headers,
        params={"status": "open"},
    )
    assert open_mine.json()["data"]["pagination"]["total"] == 0


def test_demand_update_budget_guard(client: TestClient) -> None:
    _, headers = register_student(client, "budget_owner")
    category_id = get_category_id(client)
    demand = create_demand(client, headers, category_id, budget_min=100, budget_max=300)

    conflict = client.patch(
        f"/api/demands/{demand['id']}",
        headers=headers,
        json={"budget_min": 500},
    )
    assert conflict.status_code == 422
    assert conflict.json()["error"]["code"] == "VALIDATION_ERROR"

    detail = client.get(f"/api/demands/{demand['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["budget_min"] == 100.0
    assert detail.json()["data"]["budget_max"] == 300.0


def test_demand_permissions_and_closed_visibility(
    client: TestClient,
    admin_factory,
) -> None:
    _, owner_headers = register_student(client, "owner_user")
    _, other_headers = register_student(client, "other_user")
    admin_headers = admin_factory()
    category_id = get_category_id(client)
    demand = create_demand(client, owner_headers, category_id)

    forbidden = client.patch(
        f"/api/demands/{demand['id']}",
        headers=other_headers,
        json={"title": "被抢走的需求"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "DEMAND_FORBIDDEN"

    other_list = client.get("/api/demands", params={"page_size": 50})
    assert other_list.status_code == 200
    assert other_list.json()["data"]["pagination"]["total"] == 1

    admin_update = client.patch(
        f"/api/demands/{demand['id']}",
        headers=admin_headers,
        json={"status": "closed"},
    )
    assert admin_update.status_code == 200, admin_update.text
    assert admin_update.json()["data"]["status"] == "closed"

    public_detail = client.get(f"/api/demands/{demand['id']}")
    assert public_detail.status_code == 404
    other_detail = client.get(
        f"/api/demands/{demand['id']}",
        headers=other_headers,
    )
    assert other_detail.status_code == 404
    owner_detail = client.get(
        f"/api/demands/{demand['id']}",
        headers=owner_headers,
    )
    assert owner_detail.status_code == 200
    admin_detail = client.get(
        f"/api/demands/{demand['id']}",
        headers=admin_headers,
    )
    assert admin_detail.status_code == 200
    public_list = client.get("/api/demands")
    assert public_list.json()["data"]["pagination"]["total"] == 0


def test_demand_filters_search_sort_and_pagination(client: TestClient) -> None:
    _, alice_headers = register_student(client, "alice_demand")
    _, bob_headers = register_student(client, "bob_demand")
    electronics_id = get_category_id(client, "数码电子")
    books_id = get_category_id(client, "图书教材")
    sports_id = get_category_id(client, "运动户外")

    create_demand(
        client,
        alice_headers,
        electronics_id,
        title="求购华为手机",
        description="希望成色新一些，预算充足。",
        preferred_brand="华为",
        specification="Mate 60",
        condition="like_new",
        budget_min=3000,
        budget_max=4000,
        location="东区宿舍",
        acceptable_time="周末",
        tags=["手机", "华为"],
    )
    create_demand(
        client,
        bob_headers,
        books_id,
        title="求购学习资料",
        description="需要一套完整的复习资料。",
        condition="good",
        budget_min=None,
        budget_max=100,
        location="图书馆",
        acceptable_time="工作日下午",
        tags=["考研资料"],
    )
    create_demand(
        client,
        alice_headers,
        sports_id,
        title="求购二手自行车",
        description="通勤使用，成色一般即可。",
        condition="fair",
        budget_min=500,
        budget_max=600,
        location="西区宿舍",
        acceptable_time="随时",
        tags=["自行车", "代步"],
    )

    all_demands = client.get("/api/demands")
    assert all_demands.status_code == 200
    assert all_demands.json()["data"]["pagination"]["total"] == 3

    by_category = client.get("/api/demands", params={"category_id": sports_id})
    assert by_category.json()["data"]["pagination"]["total"] == 1
    assert by_category.json()["data"]["items"][0]["title"] == "求购二手自行车"

    by_condition = client.get("/api/demands", params={"condition": "fair"})
    assert by_condition.json()["data"]["pagination"]["total"] == 1
    assert by_condition.json()["data"]["items"][0]["title"] == "求购二手自行车"

    by_location = client.get("/api/demands", params={"location": "西区"})
    assert by_location.json()["data"]["pagination"]["total"] == 1

    by_keyword = client.get("/api/demands", params={"keyword": "考研资料"})
    assert by_keyword.json()["data"]["pagination"]["total"] == 1
    assert by_keyword.json()["data"]["items"][0]["title"] == "求购学习资料"

    by_budget_min = client.get("/api/demands", params={"min_budget": 2000})
    assert by_budget_min.json()["data"]["pagination"]["total"] == 1
    assert by_budget_min.json()["data"]["items"][0]["title"] == "求购华为手机"

    by_budget_max = client.get("/api/demands", params={"max_budget": 1000})
    assert by_budget_max.json()["data"]["pagination"]["total"] == 2

    by_budget_range = client.get(
        "/api/demands",
        params={"min_budget": 300, "max_budget": 700},
    )
    assert by_budget_range.json()["data"]["pagination"]["total"] == 1
    assert by_budget_range.json()["data"]["items"][0]["title"] == "求购二手自行车"

    budget_asc = client.get("/api/demands", params={"sort": "budget_asc"})
    budgets = [item["budget_min"] if item["budget_min"] is not None else item["budget_max"] for item in budget_asc.json()["data"]["items"]]
    assert budgets == sorted(budgets)

    budget_desc = client.get("/api/demands", params={"sort": "budget_desc"})
    budgets_desc = [item["budget_max"] if item["budget_max"] is not None else item["budget_min"] for item in budget_desc.json()["data"]["items"]]
    assert budgets_desc == sorted(budgets_desc, reverse=True)

    paginated = client.get("/api/demands", params={"page": 1, "page_size": 2})
    page = paginated.json()["data"]
    assert len(page["items"]) == 2
    assert page["pagination"] == {
        "page": 1,
        "page_size": 2,
        "total": 3,
        "total_pages": 2,
    }

    second_page = client.get("/api/demands", params={"page": 2, "page_size": 2})
    assert len(second_page.json()["data"]["items"]) == 1

    invalid_range = client.get(
        "/api/demands",
        params={"min_budget": 100, "max_budget": 10},
    )
    assert invalid_range.status_code == 400
    assert invalid_range.json()["error"]["code"] == "VALIDATION_ERROR"
