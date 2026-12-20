"""跨 schema 复用的校验函数。"""

from __future__ import annotations

import re

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fff]{3,30}$")
IMAGE_URL_RE = re.compile(r"^/uploads/images/[A-Za-z0-9._-]+$")


def validate_username(value: str) -> str:
    value = value.strip()
    if not USERNAME_RE.fullmatch(value):
        raise ValueError("用户名需为 3-30 位字母、数字、下划线或中文")
    return value


def validate_password(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("密码长度不能超过 72 个字节")
    return value


def validate_tags(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    if len(value) > 10:
        raise ValueError("标签数量不能超过 10 个")
    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in value:
        tag = str(tag).strip()
        if not tag:
            continue
        if len(tag) > 20:
            raise ValueError("单个标签不能超过 20 个字符")
        if tag not in seen:
            cleaned.append(tag)
            seen.add(tag)
    return cleaned


def validate_image_urls(value: list[str] | None) -> list[str] | None:
    return _clean_image_urls(value, max_items=9, label="商品图片")


def validate_message_image_urls(value: list[str] | None) -> list[str]:
    return _clean_image_urls(value, max_items=3, label="消息图片") or []


def _clean_image_urls(
    value: list[str] | None,
    *,
    max_items: int,
    label: str,
) -> list[str] | None:
    if value is None:
        return None
    if len(value) > max_items:
        raise ValueError(f"{label}不能超过 {max_items} 张")
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw_url in value:
        url = str(raw_url).strip()
        if not IMAGE_URL_RE.fullmatch(url):
            raise ValueError("图片地址不合法，请先通过图片上传接口上传")
        if url not in seen:
            cleaned.append(url)
            seen.add(url)
    return cleaned


def validate_avatar_url(value: str | None) -> str | None:
    if value is None:
        return None
    url = str(value).strip()
    if not url:
        return None
    if not IMAGE_URL_RE.fullmatch(url):
        raise ValueError("头像地址不合法，请先通过图片上传接口上传")
    return url


def clean_required_text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("内容不能为空")
    return value


def clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def clean_message_content(value: str) -> str:
    return value.strip()
