from __future__ import annotations

from fastapi.testclient import TestClient

from campus_market_backend.core.config import settings
from tests.helpers import auth_headers, create_demand, create_item, register_user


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


def test_agent_catalog_exposes_six_agents(client: TestClient) -> None:
    response = client.get("/api/agents")
    assert response.status_code == 200, response.text
    agents = response.json()["data"]
    assert [agent["id"] for agent in agents] == [
        "demand_understanding",
        "item_parsing",
        "supply_demand_matching",
        "price_assessment",
        "communication_assistant",
        "risk_review",
    ]


def test_keyword_search_includes_specification_and_category(client: TestClient) -> None:
    category_id = get_category_id(client)
    _, headers = register_student(client, "search_user")
    create_item(
        client,
        headers,
        category_id,
        title="成色很好的耳机",
        description="自用耳机，功能正常。",
        specification="XM5-UNIQUE-2026",
        tags=["耳机"],
    )

    by_spec = client.get("/api/items", params={"keyword": "XM5-UNIQUE-2026"})
    assert by_spec.status_code == 200, by_spec.text
    assert by_spec.json()["data"]["pagination"]["total"] == 1

    by_category = client.get("/api/items", params={"keyword": "数码"})
    assert by_category.status_code == 200, by_category.text
    assert by_category.json()["data"]["pagination"]["total"] == 1


def test_item_parse_has_agent_trace(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_api_key", "")
    _, headers = register_student(client, "item_parser_user")
    response = client.post(
        "/api/items/parse",
        headers=headers,
        json={
            "text": "出一台九成新红米 K90 手机，12G+256G，售价1200元，东区图书馆面交。"
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["parser"] == "rule"
    assert data["draft"]["category_name"] == "数码电子"
    assert float(data["draft"]["price"]) == 1200
    assert data["warnings"]
    trace = data["agent_trace"]
    assert trace["workflow"] == "商品发布解析"
    assert trace["steps"][0]["agent_id"] == "item_parsing"
    assert len(trace["steps"]) >= 2


def test_demand_parse_has_agent_trace(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_api_key", "")
    _, headers = register_student(client, "demand_trace_user")
    response = client.post(
        "/api/demands/parse",
        headers=headers,
        json={"text": "求购一把机械键盘，预算100到300元，东区宿舍面交。"},
    )
    assert response.status_code == 200, response.text
    trace = response.json()["data"]["agent_trace"]
    assert trace["workflow"] == "求购需求解析"
    assert trace["steps"][0]["agent_id"] == "demand_understanding"


def test_matching_explains_self_exclusion(client: TestClient) -> None:
    category_id = get_category_id(client)
    _, headers = register_student(client, "self_only_user")
    item = create_item(client, headers, category_id, title="自己的键盘", price=600)
    demand = create_demand(client, headers, category_id, title="自己的求购")

    response = client.get(
        f"/api/matches/demands/{demand['id']}",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["matches"] == []
    assert data["excluded_self_count"] == 1
    assert any("本人" in warning for warning in data["warnings"])
    assert data["agent_trace"]["steps"]
    assert data["agent_trace"]["steps"][0]["agent_id"] == "supply_demand_matching"


def test_assistant_status_lists_agents(client: TestClient) -> None:
    _, headers = register_student(client, "status_agents_user")
    response = client.get("/api/assistant/status", headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert len(data["agents"]) == 6
    assert data["agents"][0]["id"] == "demand_understanding"
