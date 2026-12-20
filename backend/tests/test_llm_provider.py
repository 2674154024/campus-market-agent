from __future__ import annotations

import pytest

from campus_market_backend.core.config import settings
from campus_market_backend.services import llm_provider


class FakeResponse:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"choices": [{"message": {"content": "模型回复"}}]}


class FakeClient:
    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        self.args = args
        self.kwargs = kwargs

    def __enter__(self) -> "FakeClient":
        return self

    def __exit__(self, *args) -> bool:
        return False

    def post(self, url: str, *, headers: dict, json: dict) -> FakeResponse:
        FakeClient.calls.append({"url": url, "headers": headers, "json": json})
        return FakeResponse()


@pytest.fixture(autouse=True)
def fake_http(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeClient.calls = []
    monkeypatch.setattr(llm_provider.httpx, "Client", FakeClient)


def test_deepseek_provider_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "deepseek")
    monkeypatch.setattr(settings, "llm_api_key", "deepseek-test-key")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com/v1")
    monkeypatch.setattr(settings, "llm_model", "deepseek-chat")

    assert llm_provider.chat([{"role": "user", "content": "你好"}]) == "模型回复"
    call = FakeClient.calls[-1]
    assert call["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer deepseek-test-key"
    assert call["json"]["model"] == "deepseek-chat"
    assert call["json"]["messages"] == [{"role": "user", "content": "你好"}]


def test_local_provider_does_not_require_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "local")
    monkeypatch.setattr(settings, "llm_local_base_url", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(settings, "llm_local_model", "qwen2.5:7b")
    monkeypatch.setattr(settings, "llm_local_api_key", "")

    assert llm_provider.is_available() is True
    assert llm_provider.chat([{"role": "user", "content": "你好"}]) == "模型回复"
    call = FakeClient.calls[-1]
    assert call["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert "Authorization" not in call["headers"]
    assert call["json"]["model"] == "qwen2.5:7b"
    status = llm_provider.status()
    assert status["provider"] == "local"
    assert status["available"] is True


def test_status_exposes_both_providers_and_hides_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_provider", "deepseek")
    monkeypatch.setattr(settings, "llm_api_key", "secret-key")
    status = llm_provider.status()
    assert status["provider"] == "deepseek"
    assert status["available"] is True
    statuses = llm_provider.all_statuses()
    assert set(statuses) == {"deepseek", "local"}
    rendered = repr(statuses)
    assert "secret-key" not in rendered


def test_extract_json_object_handles_code_fence() -> None:
    data = llm_provider.extract_json_object(
        '```json\n{"kind": "item", "score": 0.9}\n```'
    )
    assert data == {"kind": "item", "score": 0.9}
