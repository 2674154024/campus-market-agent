from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from campus_market_backend.core.config import settings
from campus_market_backend.services import llm_provider
from tests.helpers import (
    auth_headers,
    create_demand,
    create_item,
    register_user,
)


def _category_id(client: TestClient, name: str = "数码电子") -> int:
    categories = client.get("/api/categories").json()["data"]
    return next(category["id"] for category in categories if category["name"] == name)


def _user(client: TestClient, username: str) -> tuple[dict[str, str], dict]:
    data = register_user(
        client,
        username=username,
        email=f"{username}@example.com",
        nickname=username,
    )
    return auth_headers(data["access_token"]), data["user"]


def test_status_and_guide_require_login_and_expose_providers(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert client.get("/api/assistant/status").status_code == 401
    headers, _ = _user(client, "assistant_reader")

    response = client.get("/api/assistant/status", headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert {"deepseek", "local"} <= set(data["providers"])
    assert data["llm"]["provider"] == "deepseek"
    assert data["llm"]["available"] is False
    assert data["knowledge_chunks"] > 0
    assert data["embedding_provider"] == "hash"
    assert data["vector_engine"] == "memory"

    monkeypatch.setattr(settings, "llm_provider", "local")
    local = client.get("/api/assistant/status", headers=headers).json()["data"]
    assert local["llm"]["provider"] == "local"
    assert local["llm"]["available"] is True

    buyer_guide = client.get("/api/assistant/guide", headers=headers).json()["data"]
    assert buyer_guide["title"] == "买家交易指南"
    assert len(buyer_guide["steps"]) == 5
    seller_guide = client.get(
        "/api/assistant/guide?role=seller",
        headers=headers,
    ).json()["data"]
    assert seller_guide["title"] == "卖家交易指南"


def test_price_assessment_uses_active_comparables(client: TestClient) -> None:
    category_id = _category_id(client)
    seller_headers, _ = _user(client, "price_seller")
    buyer_headers, _ = _user(client, "price_buyer")

    for price in (100, 150, 200, 300):
        create_item(
            client,
            seller_headers,
            category_id,
            title=f"价格样本 {price}",
            price=float(price),
        )
    demand = create_demand(
        client,
        buyer_headers,
        category_id,
        title="求购考试耳机",
        budget_min=120,
        budget_max=280,
    )

    response = client.post(
        "/api/assistant/price",
        headers=buyer_headers,
        json={"demand_id": demand["id"], "usage_months": 12},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["target"]["kind"] == "demand"
    assert result["target"]["id"] == demand["id"]
    assert result["available"] is True
    assert result["low"] <= result["mid"] <= result["high"]
    assert result["confidence"] in {"high", "medium", "low"}
    assert len(result["comparables"]) == 4
    assert result["factors"]
    assert "不构成交易承诺" in result["disclaimer"]
    assert result["llm_used"] is False


def test_communication_keeps_role_and_three_tones(client: TestClient) -> None:
    category_id = _category_id(client)
    seller_headers, seller = _user(client, "message_seller")
    buyer_headers, _ = _user(client, "message_buyer")
    item = create_item(
        client,
        seller_headers,
        category_id,
        title="九成新显示器",
        price=450,
    )

    response = client.post(
        "/api/assistant/communication",
        headers=buyer_headers,
        json={"item_id": item["id"], "scenario": "bargain"},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["viewer_role"] == "buyer"
    assert len(result["variants"]) == 3
    assert {variant["tone"] for variant in result["variants"]} == {
        "friendly",
        "concise",
        "firm",
    }
    assert result["safety_tips"]
    assert result["llm_used"] is False

    seller_response = client.post(
        "/api/assistant/communication",
        headers=seller_headers,
        json={"item_id": item["id"], "scenario": "meetup"},
    )
    assert seller_response.status_code == 200, seller_response.text
    seller_result = seller_response.json()["data"]
    assert seller_result["viewer_role"] == "seller"
    assert seller["username"] == "message_seller"


def test_risk_review_persists_high_risk_and_admin_can_handle_it(
    client: TestClient,
    admin_factory,
) -> None:
    headers, user = _user(client, "risk_user")
    safe = client.post(
        "/api/assistant/risk",
        headers=headers,
        json={"text": "当面验货后再付款，不提前转账"},
    )
    assert safe.status_code == 200, safe.text
    assert safe.json()["data"]["risk_level"] == "low"
    assert safe.json()["data"]["requires_admin_review"] is False
    assert safe.json()["data"]["review_id"] is None

    risky = client.post(
        "/api/assistant/risk",
        headers=headers,
        json={"text": "今天必须交易，先转定金，加微信聊"},
    )
    assert risky.status_code == 200, risky.text
    result = risky.json()["data"]
    assert result["risk_level"] == "high"
    assert result["requires_admin_review"] is True
    assert result["review_id"] is not None
    codes = {point["code"] for point in result["points"]}
    assert {"advance_payment", "off_platform_contact", "urgency_pressure"} <= codes

    assert client.get("/api/admin/risk-reviews", headers=headers).status_code == 403
    admin_headers = admin_factory()
    list_response = client.get(
        "/api/admin/risk-reviews?status=pending",
        headers=admin_headers,
    )
    assert list_response.status_code == 200, list_response.text
    page = list_response.json()["data"]
    review = next(item for item in page["items"] if item["id"] == result["review_id"])
    assert review["user"]["username"] == user["username"]
    assert review["status"] == "pending"
    assert review["risk_points"]

    action = client.patch(
        f"/api/admin/risk-reviews/{result['review_id']}",
        headers=admin_headers,
        json={"admin_note": "已提醒用户停止站外交易"},
    )
    assert action.status_code == 200, action.text
    handled = action.json()["data"]
    assert handled["status"] == "reviewed"
    assert handled["reviewer"]["username"].startswith("admin")
    assert handled["admin_note"] == "已提醒用户停止站外交易"


def test_qa_falls_back_to_knowledge_sources_without_llm(client: TestClient) -> None:
    headers, _ = _user(client, "qa_reader")
    response = client.post(
        "/api/assistant/qa",
        headers=headers,
        json={"question": "校园二手交易当面验货要注意什么？"},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["sources"]
    assert result["mode"] == "rule"
    assert result["answer"]
    assert any("大模型" in warning for warning in result["warnings"])


def test_qa_uses_llm_when_provider_is_available(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers, _ = _user(client, "qa_llm")
    monkeypatch.setattr(llm_provider, "is_available", lambda: True)
    monkeypatch.setattr(
        llm_provider,
        "chat",
        lambda messages, **kwargs: "请选择校内公共场所当面验货，不要提前转账。",
    )
    response = client.post(
        "/api/assistant/qa",
        headers=headers,
        json={"question": "当面交易要注意什么？"},
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["mode"] == "llm"
    assert "当面验货" in result["answer"]
    assert result["sources"]


def test_brief_aggregates_results_without_persisting_review(client: TestClient) -> None:
    category_id = _category_id(client)
    seller_headers, _ = _user(client, "brief_seller")
    buyer_headers, _ = _user(client, "brief_buyer")
    item = create_item(
        client,
        seller_headers,
        category_id,
        title="九成新蓝牙耳机",
        price=120,
    )
    response = client.post(
        "/api/assistant/brief",
        headers=buyer_headers,
        json={
            "item_id": item["id"],
            "scenario": "inquiry",
            "usage_months": 6,
            "context": "想确认一下耳机电池健康度",
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()["data"]
    assert result["target"]["id"] == item["id"]
    assert result["price"]["target"]["id"] == item["id"]
    assert result["communication"]["target"]["id"] == item["id"]
    assert result["risk"]["target"]["id"] == item["id"]
    assert result["risk"]["review_id"] is None
    assert result["summary"]
