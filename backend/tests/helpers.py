from __future__ import annotations

from fastapi.testclient import TestClient


def register_user(
    client: TestClient,
    *,
    username: str = "alice",
    email: str = "alice@example.com",
    password: str = "Passw0rd!",
    nickname: str | None = None,
) -> dict:
    payload: dict = {
        "username": username,
        "email": email,
        "password": password,
    }
    if nickname is not None:
        payload["nickname"] = nickname
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_item(
    client: TestClient,
    headers: dict[str, str],
    category_id: int,
    **overrides,
) -> dict:
    payload = {
        "title": "九成新机械键盘",
        "description": "自用机械键盘，青轴，功能正常，宿舍自提。",
        "category_id": category_id,
        "price": 199.5,
        "condition": "good",
        "location": "东区宿舍",
        "tags": ["键盘", "外设"],
    }
    payload.update(overrides)
    response = client.post("/api/items", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def create_demand(
    client: TestClient,
    headers: dict[str, str],
    category_id: int,
    **overrides,
) -> dict:
    payload = {
        "title": "求购一台平板电脑",
        "description": "用于记笔记和看网课，希望功能完好，可当面验货。",
        "category_id": category_id,
        "condition": "good",
        "budget_min": 500,
        "budget_max": 800,
        "quantity": 1,
        "location": "东区宿舍",
        "acceptable_time": "周末下午",
        "tags": ["平板", "学习"],
    }
    payload.update(overrides)
    response = client.post("/api/demands", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()["data"]
