from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from campus_market_backend.core.config import settings
from tests.helpers import auth_headers, register_user


def make_image(file_format: str, size: tuple[int, int] = (16, 10)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color=(120, 80, 200)).save(buffer, format=file_format)
    return buffer.getvalue()


def test_upload_image_success(
    client: TestClient,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    student = register_user(client)
    headers = auth_headers(student["access_token"])
    response = client.post(
        "/api/uploads/images",
        headers=headers,
        files={"file": ("photo.png", make_image("PNG"), "image/png")},
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["url"].startswith("/uploads/images/")
    assert data["url"].endswith(".png")
    assert data["width"] == 16
    assert data["height"] == 10

    filename = data["url"].rsplit("/", 1)[-1]
    saved = tmp_path / "images" / filename
    assert saved.exists()
    assert saved.stat().st_size > 0


def test_upload_rejects_anonymous_and_invalid_files(
    client: TestClient,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    student = register_user(client)
    headers = auth_headers(student["access_token"])

    anonymous = client.post(
        "/api/uploads/images",
        files={"file": ("photo.png", make_image("PNG"), "image/png")},
    )
    assert anonymous.status_code == 401

    not_image = client.post(
        "/api/uploads/images",
        headers=headers,
        files={"file": ("note.png", b"this is not an image", "image/png")},
    )
    assert not_image.status_code == 400
    assert not_image.json()["error"]["code"] == "UPLOAD_NOT_IMAGE"

    gif = client.post(
        "/api/uploads/images",
        headers=headers,
        files={"file": ("animated.gif", make_image("GIF"), "image/gif")},
    )
    assert gif.status_code == 400
    assert gif.json()["error"]["code"] == "UPLOAD_UNSUPPORTED_TYPE"

    empty = client.post(
        "/api/uploads/images",
        headers=headers,
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "UPLOAD_EMPTY_FILE"


def test_upload_rejects_files_over_limit(
    client: TestClient,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(settings, "max_upload_size_mb", 0)
    student = register_user(client)
    headers = auth_headers(student["access_token"])

    response = client.post(
        "/api/uploads/images",
        headers=headers,
        files={"file": ("photo.png", make_image("PNG"), "image/png")},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"
