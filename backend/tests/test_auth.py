from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import auth_headers, register_user


def test_register_login_and_me(client: TestClient) -> None:
    data = register_user(client, nickname="小艾")
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["username"] == "alice"
    assert data["user"]["nickname"] == "小艾"
    assert data["user"]["role"] == "student"
    assert "password_hash" not in data["user"]

    login = client.post(
        "/api/auth/login",
        json={"username": "ALICE", "password": "Passw0rd!"},
    )
    assert login.status_code == 200, login.text

    me = client.get("/api/users/me", headers=auth_headers(data["access_token"]))
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "alice@example.com"


def test_register_duplicates(client: TestClient) -> None:
    register_user(client)

    duplicate_username = client.post(
        "/api/auth/register",
        json={
            "username": "ALICE",
            "email": "other@example.com",
            "password": "Passw0rd!",
        },
    )
    assert duplicate_username.status_code == 409
    assert duplicate_username.json()["error"]["code"] == "USER_USERNAME_TAKEN"

    duplicate_email = client.post(
        "/api/auth/register",
        json={
            "username": "alice2",
            "email": "ALICE@example.com",
            "password": "Passw0rd!",
        },
    )
    assert duplicate_email.status_code == 409
    assert duplicate_email.json()["error"]["code"] == "USER_EMAIL_TAKEN"


def test_register_validation(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "username": "a!",
            "email": "not-an-email",
            "password": "short",
        },
    )
    assert response.status_code == 422
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_invalid_credentials_and_protected_routes(client: TestClient) -> None:
    register_user(client)

    wrong_password = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "WrongPass123!"},
    )
    assert wrong_password.status_code == 401
    assert wrong_password.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"

    anonymous = client.get("/api/users/me")
    assert anonymous.status_code == 401
    assert anonymous.json()["error"]["code"] == "AUTH_NOT_AUTHENTICATED"

    invalid_token = client.get("/api/users/me", headers=auth_headers("not-a-token"))
    assert invalid_token.status_code == 401
    assert invalid_token.json()["error"]["code"] == "AUTH_TOKEN_INVALID"


def test_profile_update_and_password_change(client: TestClient) -> None:
    data = register_user(client)
    headers = auth_headers(data["access_token"])
    user_id = data["user"]["id"]

    update = client.patch(
        "/api/users/me",
        headers=headers,
        json={
            "nickname": "新昵称",
            "email": "new@example.com",
            "phone": "13800000000",
            "campus": "主校区",
        },
    )
    assert update.status_code == 200, update.text
    assert update.json()["data"]["nickname"] == "新昵称"
    assert update.json()["data"]["email"] == "new@example.com"
    assert update.json()["data"]["id"] == user_id

    wrong_old = client.post(
        "/api/users/me/password",
        headers=headers,
        json={"old_password": "WrongPass123!", "new_password": "NewPass456!"},
    )
    assert wrong_old.status_code == 400
    assert wrong_old.json()["error"]["code"] == "USER_PASSWORD_INCORRECT"

    changed = client.post(
        "/api/users/me/password",
        headers=headers,
        json={"old_password": "Passw0rd!", "new_password": "NewPass456!"},
    )
    assert changed.status_code == 200, changed.text

    old_login = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "Passw0rd!"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/login",
        json={"username": "new@example.com", "password": "NewPass456!"},
    )
    assert new_login.status_code == 200, new_login.text


def test_profile_rejects_empty_nickname_and_duplicate_email(
    client: TestClient,
) -> None:
    register_user(client)
    other = register_user(client, username="bob", email="bob@example.com")
    headers = auth_headers(other["access_token"])

    empty_nickname = client.patch(
        "/api/users/me",
        headers=headers,
        json={"nickname": None},
    )
    assert empty_nickname.status_code == 422
    assert empty_nickname.json()["error"]["code"] == "VALIDATION_ERROR"

    duplicate_email = client.patch(
        "/api/users/me",
        headers=headers,
        json={"email": "alice@example.com"},
    )
    assert duplicate_email.status_code == 409
    assert duplicate_email.json()["error"]["code"] == "USER_EMAIL_TAKEN"


def test_admin_user_management(client: TestClient, admin_factory) -> None:
    admin_headers = admin_factory()
    student = register_user(client)
    student_headers = auth_headers(student["access_token"])

    forbidden = client.get("/api/admin/users", headers=student_headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "AUTH_FORBIDDEN"

    users = client.get("/api/admin/users", headers=admin_headers)
    assert users.status_code == 200
    page = users.json()["data"]
    assert page["pagination"]["total"] >= 2
    assert any(user["username"] == "alice" for user in page["users"])

    disabled = client.patch(
        f"/api/admin/users/{student['user']['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["data"]["is_active"] is False

    disabled_login = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "Passw0rd!"},
    )
    assert disabled_login.status_code == 403
    assert disabled_login.json()["error"]["code"] == "AUTH_ACCOUNT_DISABLED"

    existing_token = client.get("/api/users/me", headers=student_headers)
    assert existing_token.status_code == 401
    assert existing_token.json()["error"]["code"] == "AUTH_ACCOUNT_DISABLED"

    enabled = client.patch(
        f"/api/admin/users/{student['user']['id']}/status",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert enabled.status_code == 200
    assert enabled.json()["data"]["is_active"] is True


def test_admin_cannot_disable_self(client: TestClient, admin_factory) -> None:
    admin_headers = admin_factory()
    me = client.get("/api/users/me", headers=admin_headers).json()["data"]

    response = client.patch(
        f"/api/admin/users/{me['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "ADMIN_CANNOT_DISABLE_SELF"
