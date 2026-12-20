"""大模型调用统一接口。

通过 ``LLM_PROVIDER`` 在 DeepSeek 云端与本地 OpenAI 兼容服务之间切换。业务模块
只依赖 ``LLMProvider`` 接口，不直接拼接某一家供应商的请求；配置缺失或服务不可用
时由调用方降级到规则逻辑，保证演示环境没有密钥时仍可运行。
"""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any

import httpx

from campus_market_backend.core.config import settings

logger = logging.getLogger(__name__)

Message = Mapping[str, str]

_PROVIDER_ALIASES = {
    "deepseek": "deepseek",
    "cloud": "deepseek",
    "openai": "deepseek",
    "local": "local",
    "ollama": "local",
}


class LLMProvider(ABC):
    """云端与本地模型提供方的统一接口。"""

    name: str
    label: str

    @abstractmethod
    def is_available(self) -> bool:
        """当前配置是否足以发起调用。"""

    @abstractmethod
    def chat(
        self,
        messages: Sequence[Message],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """发送对话消息并返回模型回复文本。"""

    @abstractmethod
    def status(self) -> dict[str, Any]:
        """返回可展示给前端的状态摘要（不包含密钥）。"""


class OpenAICompatibleProvider(LLMProvider):
    """OpenAI Chat Completions 兼容实现，DeepSeek 与本地模型共用。"""

    def __init__(
        self,
        *,
        name: str,
        label: str,
        base_url: str,
        model: str,
        api_key: str,
        timeout_seconds: float,
        max_tokens: int,
        requires_api_key: bool = True,
    ) -> None:
        self.name = name
        self.label = label
        self.base_url = (base_url or "").strip()
        self.model = (model or "").strip()
        self._api_key = (api_key or "").strip()
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self.requires_api_key = requires_api_key

    def _unavailable_reason(self) -> str:
        if not self.base_url:
            return f"未配置 {self.label} 服务地址"
        if not self.model:
            return f"未配置 {self.label} 模型名称"
        if self.requires_api_key and not self._api_key:
            return f"未配置 {self.label} API Key"
        return ""

    def is_available(self) -> bool:
        return not self._unavailable_reason()

    def status(self) -> dict[str, Any]:
        reason = self._unavailable_reason()
        return {
            "provider": self.name,
            "label": self.label,
            "model": self.model,
            "base_url": self.base_url,
            "available": not reason,
            "reason": reason,
        }

    def _chat_url(self) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return f"{base}/chat/completions"

    def chat(
        self,
        messages: Sequence[Message],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        reason = self._unavailable_reason()
        if reason:
            raise RuntimeError(reason)

        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload = {
            "model": self.model,
            "messages": [dict(message) for message in messages],
            "temperature": settings.llm_temperature if temperature is None else temperature,
            "max_tokens": max_tokens or self.max_tokens,
        }
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.post(self._chat_url(), headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("模型响应缺少 content") from exc
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise ValueError("模型返回内容为空")
        return content


class DeepSeekProvider(OpenAICompatibleProvider):
    """DeepSeek 云端服务（OpenAI 兼容接口）。"""

    def __init__(self) -> None:
        super().__init__(
            name="deepseek",
            label="DeepSeek",
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
            requires_api_key=True,
        )


class LocalLLMProvider(OpenAICompatibleProvider):
    """本地 OpenAI 兼容服务（Ollama、LM Studio、llama.cpp 等）。"""

    def __init__(self) -> None:
        super().__init__(
            name="local",
            label="本地模型",
            base_url=settings.llm_local_base_url,
            model=settings.llm_local_model,
            api_key=settings.llm_local_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
            requires_api_key=False,
        )


def resolve_provider_name() -> str:
    """解析配置的提供方名称；未知取值返回空字符串并禁用模型调用。"""
    raw = (settings.llm_provider or "deepseek").strip().lower()
    resolved = _PROVIDER_ALIASES.get(raw)
    if not resolved:
        logger.warning("未知 LLM_PROVIDER=%s，已禁用大模型调用", raw)
        return ""
    return resolved


def _create_provider(name: str) -> LLMProvider:
    return DeepSeekProvider() if name == "deepseek" else LocalLLMProvider()


def get_provider() -> LLMProvider | None:
    """返回当前可用的提供方；未配置完整时返回 None。"""
    name = resolve_provider_name()
    if not name:
        return None
    provider = _create_provider(name)
    return provider if provider.is_available() else None


def is_available() -> bool:
    """当前配置能否发起大模型调用。"""
    return get_provider() is not None


def unavailable_reason() -> str:
    """返回当前不可用的原因；可用时返回空字符串。"""
    name = resolve_provider_name()
    if not name:
        return "未配置有效的大模型提供方"
    provider = _create_provider(name)
    return provider.status()["reason"]


def status() -> dict[str, Any]:
    """供前端展示的模型配置状态，不返回任何密钥。"""
    requested = (settings.llm_provider or "deepseek").strip().lower()
    name = resolve_provider_name()
    if not name:
        return {
            "provider": requested,
            "label": "未启用",
            "model": "",
            "base_url": "",
            "available": False,
            "reason": "不支持的 LLM_PROVIDER，仅支持 deepseek 或 local",
        }
    return _create_provider(name).status()


def chat(
    messages: Sequence[Message],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """使用当前配置的提供方发起一次对话。

    调用方应在调用前使用 ``is_available()`` 判断并准备规则降级；不可用时这里会
    抛出 ``RuntimeError``。
    """
    provider = get_provider()
    if provider is None:
        raise RuntimeError(unavailable_reason() or "大模型服务不可用")
    return provider.chat(messages, temperature=temperature, max_tokens=max_tokens)


def extract_json_object(raw: str) -> dict[str, Any]:
    """从模型回复中提取 JSON 对象，容忍代码块围栏和前后说明文字。"""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("模型未返回 JSON 对象")
        data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("模型返回的 JSON 顶层不是对象")
    return data


def chat_json(
    messages: Sequence[Message],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """调用模型并把回复解析为 JSON 对象。"""
    return extract_json_object(
        chat(messages, temperature=temperature, max_tokens=max_tokens)
    )


def all_statuses() -> dict[str, dict[str, Any]]:
    """云端与本地两个提供方的配置状态，不进行网络探测，也不包含密钥。"""
    return {
        "deepseek": DeepSeekProvider().status(),
        "local": LocalLLMProvider().status(),
    }
