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


def test_admin_categories_items_demands_and_logs(
    client: TestClient, admin_factory
) -> None:
    admin_headers = admin_factory()
    _, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    cat_id = category_id(client)

    forbidden = client.get("/api/admin/items", headers=buyer_headers)
    assert forbidden.status_code == 403

    category = client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={"name": "测试专用分类", "description": "用于接口测试", "sort_order": 99},
    )
    assert category.status_code == 201, category.text
    category_data = category.json()["data"]
    new_cat_id = category_data["id"]
    assert client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={"name": "测试专用分类"},
    ).status_code == 409
    updated = client.patch(
        f"/api/admin/categories/{new_cat_id}",
        headers=admin_headers,
        json={"description": "更新后的说明"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["description"] == "更新后的说明"

    item = create_item(
        client,
        seller_headers,
        new_cat_id,
        title="测试分类商品",
        quantity=1,
    )
    item_id = item["id"]
    admin_items = client.get(
        f"/api/admin/items?category_id={new_cat_id}&status=active",
        headers=admin_headers,
    )
    assert admin_items.status_code == 200, admin_items.text
    assert admin_items.json()["data"]["items"][0]["id"] == item_id

    offline = client.patch(
        f"/api/admin/items/{item_id}/status",
        headers=admin_headers,
        json={"status": "offline"},
    )
    assert offline.status_code == 200, offline.text
    assert offline.json()["data"]["status"] == "offline"
    assert client.get(f"/api/items/{item_id}").status_code == 404
    assert client.get(
        f"/api/admin/items?status=offline", headers=admin_headers
    ).json()["data"]["pagination"]["total"] >= 1
    online = client.patch(
        f"/api/admin/items/{item_id}/status",
        headers=admin_headers,
        json={"status": "active"},
    )
    assert online.status_code == 200

    demand = create_demand(client, buyer_headers, new_cat_id, title="测试分类需求")
    demand_id = demand["id"]
    admin_demands = client.get(
        f"/api/admin/demands?category_id={new_cat_id}", headers=admin_headers
    )
    assert admin_demands.status_code == 200
    assert admin_demands.json()["data"]["items"][0]["id"] == demand_id
    closed = client.patch(
        f"/api/admin/demands/{demand_id}/status",
        headers=admin_headers,
        json={"status": "closed"},
    )
    assert closed.status_code == 200
    assert closed.json()["data"]["status"] == "closed"

    in_use = client.delete(
        f"/api/admin/categories/{new_cat_id}", headers=admin_headers
    )
    assert in_use.status_code == 409
    assert in_use.json()["error"]["code"] == "CATEGORY_IN_USE"

    unused = client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={"name": "待删除分类"},
    ).json()["data"]
    deleted = client.delete(
        f"/api/admin/categories/{unused['id']}", headers=admin_headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["data"]["message"] == "分类已删除"

    logs = client.get(
        "/api/admin/logs?action=admin.item.status", headers=admin_headers
    )
    assert logs.status_code == 200, logs.text
    assert logs.json()["data"]["pagination"]["total"] >= 2
    assert all(
        entry["action"] == "admin.item.status"
        for entry in logs.json()["data"]["items"]
    )


def test_report_moderation_updates_item_and_credit(
    client: TestClient, admin_factory
) -> None:
    admin_headers = admin_factory()
    seller, seller_headers = make_student(client, "seller")
    _, buyer_headers = make_student(client, "buyer")
    item = create_item(client, seller_headers, category_id(client))
    report_payload = {
        "target_type": "item",
        "target_id": item["id"],
        "reason": "疑似虚假描述",
        "description": "描述与实际情况可能不符",
    }
    created = client.post("/api/reports", headers=buyer_headers, json=report_payload)
    assert created.status_code == 201, created.text
    report = created.json()["data"]
    assert report["status"] == "pending"
    assert report["target_user"]["id"] == seller["id"]
    duplicate = client.post("/api/reports", headers=buyer_headers, json=report_payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "REPORT_DUPLICATE"

    mine = client.get("/api/reports/mine", headers=buyer_headers)
    assert mine.json()["data"]["pagination"]["total"] == 1
    assert client.get("/api/admin/reports", headers=buyer_headers).status_code == 403
    pending = client.get("/api/admin/reports?status=pending", headers=admin_headers)
    assert pending.status_code == 200, pending.text
    assert pending.json()["data"]["items"][0]["id"] == report["id"]

    upheld = client.patch(
        f"/api/admin/reports/{report['id']}",
        headers=admin_headers,
        json={"action": "uphold", "admin_note": "核实后下架"},
    )
    assert upheld.status_code == 200, upheld.text
    handled = upheld.json()["data"]
    assert handled["status"] == "upheld"
    assert handled["admin_note"] == "核实后下架"
    assert handled["handled_by"] is not None
    assert client.get(
        f"/api/admin/reports?status=upheld", headers=admin_headers
    ).json()["data"]["pagination"]["total"] == 1

    offline_item = client.get(
        f"/api/items/{item['id']}", headers=seller_headers
    ).json()["data"]
    assert offline_item["status"] == "offline"
    assert client.get(f"/api/items/{item['id']}").status_code == 404
    seller_credit = client.get(f"/api/credits/{seller['id']}").json()["data"]
    assert seller_credit["score"] == 90
    assert seller_credit["reports_upheld"] == 1
    already_handled = client.patch(
        f"/api/admin/reports/{report['id']}",
        headers=admin_headers,
        json={"action": "reject"},
    )
    assert already_handled.status_code == 409

    logs = client.get(
        "/api/admin/logs?action=report.upheld", headers=admin_headers
    ).json()["data"]
    assert logs["pagination"]["total"] == 1


def test_knowledge_documents_crud_and_assistant_index(
    client: TestClient, admin_factory
) -> None:
    admin_headers = admin_factory()
    _, seller_headers = make_student(client, "seller")

    before = client.get(
        "/api/assistant/status", headers=admin_headers
    ).json()["data"]["knowledge_chunks"]
    assert client.post(
        "/api/admin/knowledge-docs",
        headers=seller_headers,
        json={"title": "无权限测试", "category": "交易规则", "content": "内容"},
    ).status_code == 403

    created = client.post(
        "/api/admin/knowledge-docs",
        headers=admin_headers,
        json={
            "title": "押金核验测试规则",
            "category": "交易规则",
            "content": (
                "ZQX-ONLY 校园交易规则：任何要求先支付押金的交易都应立即停止，"
                "不要向陌生账户转账。"
            ),
            "status": "published",
        },
    )
    assert created.status_code == 201, created.text
    doc = created.json()["data"]
    doc_id = doc["id"]
    assert doc["author"]["id"] > 0
    listed = client.get(
        "/api/admin/knowledge-docs?status=published&keyword=押金核验",
        headers=admin_headers,
    )
    assert listed.json()["data"]["pagination"]["total"] == 1
    assert client.get(
        f"/api/admin/knowledge-docs/{doc_id}", headers=admin_headers
    ).status_code == 200

    after = client.get(
        "/api/assistant/status", headers=admin_headers
    ).json()["data"]["knowledge_chunks"]
    assert after == before + 1
    qa = client.post(
        "/api/assistant/qa",
        headers=admin_headers,
        json={"question": "ZQX-ONLY 可以先支付押金吗？"},
    )
    assert qa.status_code == 200, qa.text
    qa_data = qa.json()["data"]
    assert any(source["document"] == "押金核验测试规则" for source in qa_data["sources"])

    draft = client.patch(
        f"/api/admin/knowledge-docs/{doc_id}",
        headers=admin_headers,
        json={"status": "draft"},
    )
    assert draft.status_code == 200
    assert draft.json()["data"]["status"] == "draft"
    after_draft = client.get(
        "/api/assistant/status", headers=admin_headers
    ).json()["data"]["knowledge_chunks"]
    assert after_draft == before

    deleted = client.delete(
        f"/api/admin/knowledge-docs/{doc_id}", headers=admin_headers
    )
    assert deleted.status_code == 200
    assert client.get(
        f"/api/admin/knowledge-docs/{doc_id}", headers=admin_headers
    ).status_code == 404
    logs = client.get(
        "/api/admin/logs?action=knowledge.create", headers=admin_headers
    ).json()["data"]
    assert logs["pagination"]["total"] == 1
