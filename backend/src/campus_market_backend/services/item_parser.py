"""商品解析 Agent：把卖家自由文本转换为可确认的商品结构化字段。"""

from __future__ import annotations

import logging
import re
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from campus_market_backend.core.config import settings
from campus_market_backend.models.category import Category
from campus_market_backend.schemas.item import (
    ItemDraft,
    ItemParseResult,
    ItemParseSource,
)
from campus_market_backend.services import agent_registry, llm_provider
from campus_market_backend.services.demand_parser import (
    _condition_from_text,
    _condition_from_value,
    _detect_brand,
    _detect_category,
    _detect_location,
    _detect_quantity,
    _detect_specification,
    _detect_tags,
    _detect_time,
    _make_title,
    _normalize,
    _parse_quantity_value,
    _resolve_category,
    _safe_tags,
    _to_decimal,
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "你是校园二手交易平台的商品解析 Agent。请把卖家的出售描述解析为一个 JSON 对象，"
    "只输出 JSON，不要输出 Markdown 或解释文字。JSON 必须包含这些键：\n"
    "- title：商品标题（2-100 字）；\n"
    "- description：商品描述；\n"
    "- category_id：分类 id，不知道填 null；\n"
    "- price：卖家想要的售价（数字，不知道填 null）；\n"
    "- original_price：原价（数字，不知道填 null）；\n"
    "- condition：成色，只能是 new、like_new、good、fair 或 null；\n"
    "- quantity：数量（1-99，未知填 1）；\n"
    "- brand、specification、location、available_time：可为 null；\n"
    "- tags：标签数组。\n"
    "不要编造卖家没有说的信息；价格必须是正数；字段无法确认时宁可为 null。"
)


def _detect_prices(text: str) -> tuple[Decimal | None, Decimal | None]:
    original = None
    original_match = re.search(
        r"原价\s*(?:为|是|[:：])?\s*[¥￥]?\s*(\d+(?:\.\d+)?)\s*(?:元)?",
        text,
    )
    if original_match:
        original = _positive_decimal(original_match.group(1))

    remaining = re.sub(
        r"原价\s*(?:为|是|[:：])?\s*[¥￥]?\s*\d+(?:\.\d+)?\s*(?:元)?",
        " ",
        text,
    )
    price_match = re.search(
        r"(?:现价|售价|价格|转让价|一口价|出手价|卖价|出|卖|¥|￥)"
        r"\s*(?:为|是|[:：])?\s*[¥￥]?\s*(\d+(?:\.\d+)?)\s*(?:元)?",
        remaining,
    )
    if not price_match:
        price_match = re.search(
            r"(\d+(?:\.\d+)?)\s*元\s*(?:出|出售|转让|卖|带走)?",
            remaining,
        )
    price = _positive_decimal(price_match.group(1)) if price_match else None
    return price, original


def _positive_decimal(value: Any) -> Decimal | None:
    try:
        number = _to_decimal(value)
    except (TypeError, ValueError):
        return None
    if number is not None and number > 0:
        return number
    return None


def _clean_title(text: str) -> str:
    title = _make_title(text).strip()
    title = re.sub(
        r"^(?:闲置)?(?:出手|出售|转让|卖|出)\s*[:：]?\s*",
        "",
        title,
    ).strip()
    title = re.sub(r"[，。；,;]+$", "", title).strip()
    if len(title) < 2:
        title = (title + "闲置商品")[:100]
    return title[:100]


def _missing_fields(draft: ItemDraft) -> list[str]:
    missing: list[str] = []
    if draft.category_id is None:
        missing.append("category_id")
    if draft.price is None:
        missing.append("price")
    if draft.original_price is None:
        missing.append("original_price")
    if draft.condition is None:
        missing.append("condition")
    if not draft.brand:
        missing.append("brand")
    if not draft.specification:
        missing.append("specification")
    if not draft.location:
        missing.append("location")
    if not draft.available_time:
        missing.append("available_time")
    if not draft.tags:
        missing.append("tags")
    return missing


def _rule_confidence(
    *,
    category_confidence: float,
    price: Decimal | None,
    original: Decimal | None,
    condition,
    quantity_explicit: bool,
    brand_confidence: float,
    spec_confidence: float,
    location_confidence: float,
    time_confidence: float,
    has_tags: bool,
) -> dict[str, float]:
    return {
        "title": 0.7,
        "category_id": category_confidence,
        "price": 0.85 if price is not None else 0.0,
        "original_price": 0.8 if original is not None else 0.0,
        "condition": 0.8 if condition is not None else 0.0,
        "quantity": 0.85 if quantity_explicit else 0.1,
        "brand": brand_confidence,
        "specification": spec_confidence,
        "location": location_confidence,
        "available_time": time_confidence,
        "tags": 0.6 if has_tags else 0.0,
    }


def _parse_with_rules(text: str, categories: list[Category]) -> tuple[ItemDraft, dict[str, Any]]:
    category, category_term, category_confidence = _detect_category(text, categories)
    price, original_price = _detect_prices(text)
    condition = _condition_from_text(text)
    quantity, quantity_explicit = _detect_quantity(text)
    brand, brand_confidence = _detect_brand(text)
    specification, specification_confidence = _detect_specification(text)
    location, location_confidence = _detect_location(text)
    available_time, time_confidence = _detect_time(text)
    tags = _detect_tags(text, category_term)

    draft = ItemDraft(
        title=_clean_title(text),
        description=text,
        category_id=category.id if category else None,
        category_name=category.name if category else None,
        price=price,
        original_price=original_price,
        condition=condition,
        quantity=quantity,
        brand=brand,
        specification=specification,
        location=location,
        available_time=available_time,
        tags=tags,
    )
    confidence = _rule_confidence(
        category_confidence=category_confidence,
        price=price,
        original=original_price,
        condition=condition,
        quantity_explicit=quantity_explicit,
        brand_confidence=brand_confidence,
        spec_confidence=specification_confidence,
        location_confidence=location_confidence,
        time_confidence=time_confidence,
        has_tags=bool(tags),
    )
    return draft, {
        "confidence": confidence,
        "missing_fields": _missing_fields(draft),
    }


def _build_messages(
    text: str,
    categories: list[Category],
    *,
    attempt: int,
) -> list[dict[str, str]]:
    category_text = "\n".join(
        f"- id={category.id}, 名称={category.name}" for category in categories
    )
    system = SYSTEM_PROMPT
    if category_text:
        system += f"\n可选分类：\n{category_text}"
    if attempt > 1:
        system += "\n上一次输出无法解析为合法 JSON，本次必须只返回一个 JSON 对象。"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"卖家描述：{text}"},
    ]


def _call_llm(text: str, categories: list[Category], *, attempt: int = 1) -> str:
    return llm_provider.chat(
        _build_messages(text, categories, attempt=attempt),
        temperature=0.1,
        max_tokens=settings.llm_max_tokens,
    )


def _normalize_llm_draft(
    data: dict[str, Any],
    text: str,
    categories: list[Category],
    rule_draft: ItemDraft,
    rule_confidence: dict[str, float],
) -> tuple[ItemDraft, dict[str, Any]]:
    category, _, category_confidence = _resolve_category(
        data.get("category_id"), categories, text
    )
    price = _positive_decimal(data.get("price"))
    original_price = _positive_decimal(data.get("original_price"))
    condition = _condition_from_value(data.get("condition"))
    quantity, quantity_explicit = _parse_quantity_value(data.get("quantity"))
    brand = str(data.get("brand") or "").strip()[:50] or None
    specification = str(data.get("specification") or "").strip()[:100] or None
    location = str(data.get("location") or "").strip()[:100] or None
    available_time = str(data.get("available_time") or "").strip()[:100] or None
    raw_tags = data.get("tags")
    tags = _safe_tags(raw_tags) if raw_tags is not None else []
    title = _clean_title(str(data.get("title") or text))

    draft = ItemDraft(
        title=title or rule_draft.title,
        description=str(data.get("description") or text)[:4000].strip() or rule_draft.description,
        category_id=category.id if category else None,
        category_name=category.name if category else None,
        price=price if price is not None else rule_draft.price,
        original_price=original_price if original_price is not None else rule_draft.original_price,
        condition=condition if condition is not None else rule_draft.condition,
        quantity=quantity,
        brand=brand or rule_draft.brand,
        specification=specification or rule_draft.specification,
        location=location or rule_draft.location,
        available_time=available_time or rule_draft.available_time,
        tags=tags or rule_draft.tags,
    )
    raw_confidence = data.get("confidence")
    confidence = dict(rule_confidence)
    if isinstance(raw_confidence, dict):
        for key, value in raw_confidence.items():
            if key in confidence and isinstance(value, (int, float)):
                confidence[key] = max(0.0, min(1.0, float(value)))
    confidence["category_id"] = max(confidence.get("category_id", 0.0), category_confidence)
    confidence["price"] = max(
        confidence.get("price", 0.0),
        0.85 if draft.price is not None else 0.0,
    )
    confidence["original_price"] = max(
        confidence.get("original_price", 0.0),
        0.8 if draft.original_price is not None else 0.0,
    )
    confidence["condition"] = max(
        confidence.get("condition", 0.0),
        0.8 if draft.condition is not None else 0.0,
    )
    confidence["quantity"] = max(
        confidence.get("quantity", 0.0),
        0.85 if quantity_explicit else 0.1,
    )
    return draft, {
        "confidence": confidence,
        "missing_fields": _missing_fields(draft),
    }


def _trace(
    *,
    parser: ItemParseSource,
    draft: ItemDraft,
    warnings: list[str],
) -> Any:
    provider = llm_provider.status().get("label") or "大模型"
    steps = [
        agent_registry.trace_step(
            "item_parsing",
            "规则预扫描",
            f"识别标题、价格、成色、分类等字段，标题为「{draft.title}」",
        )
    ]
    if parser == ItemParseSource.llm:
        steps.append(
            agent_registry.trace_step(
                "item_parsing",
                "大模型结构化抽取",
                "已组合大模型输出与规则结果，生成可确认的商品草稿",
                provider=provider,
            )
        )
        steps.append(
            agent_registry.trace_step(
                "item_parsing",
                "JSON Schema 校验",
                "字段格式、数量与标签数量均通过校验",
            )
        )
    else:
        steps.append(
            agent_registry.trace_step(
                "item_parsing",
                "大模型结构化抽取",
                "大模型不可用或返回失败，自动降级为规则解析",
                status="fallback",
                provider=provider,
            )
        )
    summary = (
        f"解析完成，共发现 {len(_missing_fields(draft))} 个待确认字段"
        if warnings
        else "解析完成，字段已准备好供用户确认"
    )
    return agent_registry.build_trace("商品发布解析", summary, steps)


def parse_item_text(db: Session, text: str) -> ItemParseResult:
    categories = list(
        db.scalars(select(Category).order_by(Category.sort_order, Category.id))
    )
    normalized = _normalize(text)
    rule_draft, rule_meta = _parse_with_rules(normalized, categories)
    if llm_provider.is_available():
        for attempt in (1, 2):
            try:
                raw = _call_llm(normalized, categories, attempt=attempt)
                data = llm_provider.extract_json_object(raw)
                draft, meta = _normalize_llm_draft(
                    data,
                    normalized,
                    categories,
                    rule_draft,
                    rule_meta["confidence"],
                )
                result = ItemParseResult(
                    draft=draft,
                    parser=ItemParseSource.llm,
                    confidence=meta["confidence"],
                    missing_fields=meta["missing_fields"],
                    warnings=[],
                )
                return result.model_copy(
                    update={
                        "agent_trace": _trace(
                            parser=result.parser,
                            draft=draft,
                            warnings=result.warnings,
                        )
                    }
                )
            except Exception as exc:  # noqa: BLE001 - 模型输出和网络问题都需要降级
                logger.warning("大模型商品解析失败（第 %s 次）: %s", attempt, exc)
        warnings = ["智能解析暂时不可用，已按规则预填，请核对后保存"]
    else:
        warnings = ["未配置大模型 API，已使用规则预填，请核对后保存"]
    result = ItemParseResult(
        draft=rule_draft,
        parser=ItemParseSource.rule,
        confidence=rule_meta["confidence"],
        missing_fields=rule_meta["missing_fields"],
        warnings=warnings,
    )
    return result.model_copy(
        update={
            "agent_trace": _trace(
                parser=result.parser,
                draft=rule_draft,
                warnings=warnings,
            )
        }
    )
