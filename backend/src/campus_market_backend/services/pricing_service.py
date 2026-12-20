"""价格与成色参考：同类在售样本规则估值 + 可选大模型解释。"""

from __future__ import annotations

import logging
import math
import statistics
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from campus_market_backend.models import Item, User
from campus_market_backend.schemas.assistant import (
    AssistantTarget,
    PriceComparable,
    PriceFactor,
    PriceRequest,
    PriceResult,
    RiskLevel,
)
from campus_market_backend.schemas.item import ItemCondition, ItemStatus
from campus_market_backend.services import agent_registry, llm_provider
from campus_market_backend.services.assistant_common import (
    AssistantContext,
    condition_label,
    format_budget,
    format_money,
    load_assistant_context,
    request_llm_json,
)

logger = logging.getLogger(__name__)

# 用于把不同成色的价格折算到“成色良好”的基准，再按标的成色还原。
_CONDITION_PRICE_FACTOR: dict[str, float] = {
    ItemCondition.new.value: 1.12,
    ItemCondition.like_new.value: 1.0,
    ItemCondition.good.value: 0.88,
    ItemCondition.fair.value: 0.70,
}

_CONFIDENCE_LABELS = {"high": "高", "medium": "中", "low": "低"}

_PRICING_SYSTEM_PROMPT = """你是校园二手交易的价格分析助手。
你的任务是仅对已经计算好的规则估值结果做解释，禁止修改 low、mid、high 三个数值。
只输出一个 JSON 对象，不要输出 Markdown 代码块。字段：
- summary: 一段不超过 120 字的中文说明。
- factors: 3-5 个因素，每项包含 label、impact、detail；impact 只能是 up、down、neutral。
- warnings: 最多 2 条简短提醒。
不要编造样本或价格，不要承诺成交。"""


def _condition_factor(value: ItemCondition | str | None) -> float:
    if value is None:
        return _CONDITION_PRICE_FACTOR[ItemCondition.good.value]
    raw = value.value if isinstance(value, ItemCondition) else str(value)
    return _CONDITION_PRICE_FACTOR.get(raw, _CONDITION_PRICE_FACTOR[ItemCondition.good.value])


def _percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    position = (len(values) - 1) * ratio
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[int(position)]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


def _load_comparables(
    db: Session,
    *,
    category_id: int,
    exclude_item_id: int | None,
) -> list[Item]:
    stmt = (
        select(Item)
        .where(
            Item.category_id == category_id,
            Item.status == ItemStatus.active.value,
        )
        .order_by(Item.created_at.desc(), Item.id.desc())
        .limit(80)
    )
    if exclude_item_id is not None:
        stmt = stmt.where(Item.id != exclude_item_id)
    return list(db.scalars(stmt).all())


def _usage_factor(usage_months: int | None) -> float:
    if not usage_months:
        return 1.0
    # 每满 1 个月折减 0.4%，最多折减到 72%；该系数只作为参考，提示用户自行校准。
    return max(0.72, 1 - min(usage_months, 72) * 0.004)


def _round_money(value: float) -> float:
    return round(max(0.0, float(value)), 2)


def _make_comparables(
    items: Iterable[Item],
    *,
    target_factor: float,
    usage_factor: float,
    mid: float,
) -> list[PriceComparable]:
    ranked: list[tuple[float, ItemCondition, Item]] = []
    for item in items:
        try:
            condition = ItemCondition(item.condition)
        except ValueError:
            condition = ItemCondition.good
        adjusted = float(item.price) / _CONDITION_PRICE_FACTOR[condition.value]
        adjusted = adjusted * target_factor * usage_factor
        ranked.append((abs(adjusted - mid), condition, item))
    ranked.sort(key=lambda entry: entry[0])
    return [
        PriceComparable(
            id=item.id,
            title=item.title,
            price=float(item.price),
            condition=condition,
            condition_label=condition_label(condition),
            location=item.location,
            created_at=item.created_at,
        )
        for _, condition, item in ranked[:6]
    ]


def _rule_factors(
    context: AssistantContext,
    *,
    sample_count: int,
    target_factor: float,
    usage_months: int | None,
    usage_factor: float,
) -> list[PriceFactor]:
    target = context.target
    factors = [
        PriceFactor(
            label="同分类在售样本",
            impact="neutral",
            detail=f"同分类有效在售样本 {sample_count} 件，作为估算基准。",
        ),
        PriceFactor(
            label="成色调整",
            impact="up" if target_factor > 1 else "down" if target_factor < 1 else "neutral",
            detail=(
                f"按标的成色「{condition_label(target.condition)}」"
                f"应用系数 {target_factor:.2f}。"
            ),
        ),
    ]
    if usage_months and usage_months > 0:
        factors.append(
            PriceFactor(
                label="使用时长",
                impact="down",
                detail=f"按已使用 {usage_months} 个月、系数 {usage_factor:.2f} 折减；该数据为自报信息。",
            )
        )
    if target.kind == "demand":
        factors.append(
            PriceFactor(
                label="求购预算",
                impact="neutral",
                detail=f"用户预算 {format_budget(target.budget_min, target.budget_max)}。",
            )
        )
    else:
        factors.append(
            PriceFactor(
                label="当前挂牌价",
                impact="neutral",
                detail=f"当前挂牌价 {format_money(target.price or 0)}。",
            )
        )
    return factors


def _no_sample_result(context: AssistantContext) -> PriceResult:
    target = context.target
    if target.kind == "item":
        summary = (
            f"{context.target_label}所在分类暂无足够的在售样本，"
            "暂时无法给出可靠参考区间。建议结合同款历史成交价、成色和配件情况人工判断。"
        )
    else:
        summary = (
            f"{context.target_label}所在分类暂无足够的在售样本，"
            "暂时无法给出可靠参考区间。建议先观察同类在售价格或调整求购条件。"
        )
    return PriceResult(
        target=target,
        available=False,
        low=0.0,
        mid=0.0,
        high=0.0,
        confidence="low",
        confidence_label="低",
        summary=summary,
        factors=[
            PriceFactor(
                label="同分类在售样本",
                impact="neutral",
                detail="当前分类下没有可供比较的在售商品。",
            )
        ],
        comparables=[],
        warnings=["暂无足够的同类在售样本，未生成参考价格。"],
    )


def _format_sample_text(comparables: list[PriceComparable]) -> str:
    lines = []
    for index, item in enumerate(comparables[:5], start=1):
        lines.append(
            f"{index}. {item.title}：{format_money(item.price)}，"
            f"成色{item.condition_label}，地点{item.location or '未填写'}"
        )
    return "\n".join(lines) or "无可用样本"


def _apply_llm_explanation(
    result: PriceResult,
    context: AssistantContext,
    *,
    usage_months: int | None,
) -> PriceResult:
    if not result.available:
        return result
    user_prompt = (
        f"标的：{context.target_label}\n"
        f"分类：{context.target.category_name or '未填写'}\n"
        f"成色：{condition_label(context.target.condition)}\n"
        f"当前价格/预算：{context.target.price if context.target.kind == 'item' else format_budget(context.target.budget_min, context.target.budget_max)}\n"
        f"使用时长（月）：{usage_months if usage_months is not None else '未提供'}\n"
        f"规则区间：低 {result.low:.2f}，中 {result.mid:.2f}，高 {result.high:.2f}\n"
        f"参考样本：\n{_format_sample_text(result.comparables)}\n"
        "请仅对以上结果做解释，不要改变数值。"
    )
    llm_result = request_llm_json(
        [
            {"role": "system", "content": _PRICING_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
    )
    if llm_result.warning:
        return result.model_copy(update={"warnings": [*result.warnings, llm_result.warning]})
    data = llm_result.data
    if not data:
        return result

    summary_raw = data.get("summary")
    factors: list[PriceFactor] = list(result.factors)
    warnings = list(result.warnings)
    if isinstance(summary_raw, str) and summary_raw.strip():
        summary = summary_raw.strip()[:500]
    else:
        summary = result.summary

    raw_factors = data.get("factors")
    if isinstance(raw_factors, list):
        seen_labels = {factor.label for factor in factors}
        for raw_factor in raw_factors[:5]:
            if not isinstance(raw_factor, dict):
                continue
            try:
                factor = PriceFactor.model_validate(raw_factor)
            except ValueError:
                continue
            if factor.label in seen_labels:
                continue
            factors.append(factor)
            seen_labels.add(factor.label)

    raw_warnings = data.get("warnings")
    if isinstance(raw_warnings, list):
        for raw_warning in raw_warnings[:3]:
            warning = str(raw_warning).strip()
            if warning and warning not in warnings:
                warnings.append(warning[:200])

    return result.model_copy(
        update={
            "summary": summary,
            "factors": factors,
            "warnings": warnings,
            "llm_used": True,
        }
    )


def _price_trace(
    result: PriceResult,
    *,
    sample_count: int,
    target_factor: float,
    usage_factor: float,
    usage_months: int | None,
):
    steps = [
        agent_registry.trace_step(
            "price_assessment",
            "同分类样本统计",
            (
                f"在同类在售商品中找到 {sample_count} 件有效样本，并按成色与使用时长归一化。"
                if sample_count
                else "同类在售商品暂无可用样本。"
            ),
            status="completed" if sample_count else "fallback",
        ),
        agent_registry.trace_step(
            "price_assessment",
            "成色与时长校正",
            (
                f"目标成色系数 {target_factor:.2f}，使用时长系数 {usage_factor:.2f}。"
                if usage_months is not None
                else f"目标成色系数 {target_factor:.2f}；未提供使用时长，按默认系数 1.00 处理。"
            ),
            status="completed" if sample_count else "skipped",
        ),
    ]
    if result.available:
        steps.append(
            agent_registry.trace_step(
                "price_assessment",
                "生成参考区间",
                (
                    f"低 {result.low:.2f} 元、中位 {result.mid:.2f} 元、高 {result.high:.2f} 元；"
                    f"置信度 {result.confidence_label}。"
                ),
            )
        )
    if result.llm_used:
        steps.append(
            agent_registry.trace_step(
                "price_assessment",
                "大模型解释",
                "在规则区间基础上补充解释因素；未修改价格数值。",
                provider=str(llm_provider.status().get("label", "大模型")),
            )
        )
    else:
        steps.append(
            agent_registry.trace_step(
                "price_assessment",
                "规则降级",
                "当前未使用大模型，直接输出规则给出的参考区间和影响因素。",
                status="fallback",
            )
        )
    return agent_registry.build_trace(
        "价格评估 Agent 工作流",
        result.summary[:240],
        steps,
    )


def evaluate_price(
    db: Session,
    actor: User,
    request: PriceRequest,
    *,
    context: AssistantContext | None = None,
) -> PriceResult:
    """基于同分类在售样本估价，可附加最多 5 条 LLM 解释因素。"""
    current_context = context or load_assistant_context(
        db,
        actor,
        item_id=request.item_id,
        demand_id=request.demand_id,
    )
    if current_context is None:
        raise ValueError("价格评估缺少商品或求购需求上下文")

    target = current_context.target
    comparable_items = _load_comparables(
        db,
        category_id=current_context.category_id,
        exclude_item_id=target.id if target.kind == "item" else None,
    )
    if len(comparable_items) < 1:
        result = _no_sample_result(current_context)
        trace = _price_trace(
            result,
            sample_count=0,
            target_factor=1.0,
            usage_factor=_usage_factor(request.usage_months),
            usage_months=request.usage_months,
        )
        return result.model_copy(update={"agent_trace": trace})

    target_condition = target.condition or ItemCondition.good
    target_factor = _condition_factor(target_condition)
    usage_factor = _usage_factor(request.usage_months)

    normalized_prices: list[float] = []
    for item in comparable_items:
        try:
            condition = ItemCondition(item.condition)
        except ValueError:
            condition = ItemCondition.good
        normalized = float(item.price) / _CONDITION_PRICE_FACTOR[condition.value]
        normalized_prices.append(normalized * target_factor * usage_factor)

    normalized_prices.sort()
    mid = statistics.median(normalized_prices)
    if len(normalized_prices) >= 3:
        low = _percentile(normalized_prices, 0.25)
        high = _percentile(normalized_prices, 0.75)
    else:
        low = mid * 0.9
        high = mid * 1.1

    low = _round_money(low)
    mid = _round_money(mid)
    high = _round_money(max(high, low))
    if len(normalized_prices) >= 6:
        confidence = "high"
    elif len(normalized_prices) >= 3:
        confidence = "medium"
    else:
        confidence = "low"

    sample_count = len(normalized_prices)
    comparables = _make_comparables(
        comparable_items,
        target_factor=target_factor,
        usage_factor=usage_factor,
        mid=mid,
    )
    factors = _rule_factors(
        current_context,
        sample_count=sample_count,
        target_factor=target_factor,
        usage_months=request.usage_months,
        usage_factor=usage_factor,
    )
    warnings: list[str] = []
    if sample_count < 3:
        warnings.append("同类样本较少，参考区间可信度较低。")
    if target.kind == "item" and target.price is not None:
        if target.price > high * 1.3:
            warnings.append("当前挂牌价高于参考区间，可结合成色和配件情况评估议价空间。")
        elif target.price < low * 0.7:
            warnings.append("当前挂牌价明显低于参考区间，请核实成色、配件是否与描述一致。")
    if target.kind == "demand":
        if target.budget_max is not None and target.budget_max < low:
            warnings.append("求购预算上限低于参考区间，可适当提高预算或放宽成色要求。")
        elif target.budget_min is not None and target.budget_min > high:
            warnings.append("求购预算下限高于参考区间，预算相对充足。")

    if target.kind == "item":
        summary = (
            f"基于同分类 {sample_count} 件在售样本，按成色调整后参考价约 "
            f"{format_money(low)}–{format_money(high)}，中位价 {format_money(mid)}；"
            f"当前挂牌价 {format_money(target.price or 0)}。"
        )
    else:
        summary = (
            f"基于同分类 {sample_count} 件在售样本，按成色和预算条件估算参考价约 "
            f"{format_money(low)}–{format_money(high)}，中位价 {format_money(mid)}；"
            f"预算 {format_budget(target.budget_min, target.budget_max)}。"
        )

    result = PriceResult(
        target=target,
        available=True,
        low=low,
        mid=mid,
        high=high,
        confidence=confidence,
        confidence_label=_CONFIDENCE_LABELS[confidence],
        summary=summary,
        factors=factors,
        comparables=comparables[:6],
        warnings=warnings,
        llm_used=False,
    )
    result = _apply_llm_explanation(
        result,
        current_context,
        usage_months=request.usage_months,
    )
    trace = _price_trace(
        result,
        sample_count=sample_count,
        target_factor=target_factor,
        usage_factor=usage_factor,
        usage_months=request.usage_months,
    )
    return result.model_copy(update={"agent_trace": trace})
