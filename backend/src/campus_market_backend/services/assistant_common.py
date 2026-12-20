"""M5 交易助手的公共上下文与降级调用工具。"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import User
from campus_market_backend.schemas.assistant import AssistantTarget, ViewerRole
from campus_market_backend.schemas.demand import DemandOut
from campus_market_backend.schemas.item import ItemCondition, ItemOut
from campus_market_backend.services import demand_service, item_service, llm_provider

logger = logging.getLogger(__name__)

CONDITION_LABELS: dict[str, str] = {
    ItemCondition.new.value: "全新",
    ItemCondition.like_new.value: "几乎全新",
    ItemCondition.good.value: "成色良好",
    ItemCondition.fair.value: "有使用痕迹",
}

ROLE_LABELS: dict[ViewerRole, str] = {
    ViewerRole.buyer: "买家",
    ViewerRole.seller: "卖家",
}


@dataclass(frozen=True)
class AssistantContext:
    """面向交易助手的商品/求购需求统一上下文。"""

    target: AssistantTarget
    viewer_role: ViewerRole
    category_id: int
    description: str
    tags: tuple[str, ...] = field(default_factory=tuple)
    brand: str | None = None
    specification: str | None = None
    quantity: int = 1

    @property
    def role_label(self) -> str:
        return ROLE_LABELS[self.viewer_role]

    @property
    def target_label(self) -> str:
        prefix = "商品" if self.target.kind == "item" else "求购"
        return f"{prefix}《{self.target.title}》"

    @property
    def is_item(self) -> bool:
        return self.target.kind == "item"


@dataclass(frozen=True)
class JsonLLMResult:
    data: dict[str, Any] | None
    warning: str | None = None


def request_llm_json(
    messages: Sequence[dict[str, str]],
) -> JsonLLMResult:
    """在当前提供方可用时请求 JSON；不可用返回空，调用失败给出降级提示。"""
    if not llm_provider.is_available():
        return JsonLLMResult(None)
    try:
        return JsonLLMResult(llm_provider.chat_json(messages))
    except Exception as exc:  # noqa: BLE001 - 外部模型错误必须降级
        logger.warning("大模型 JSON 调用失败: %s", exc)
        return JsonLLMResult(None, "大模型调用失败，已使用规则结果")


def condition_label(value: ItemCondition | str | None) -> str:
    if value is None:
        return "未指定"
    raw = value.value if isinstance(value, ItemCondition) else str(value)
    return CONDITION_LABELS.get(raw, raw)


def format_money(value: float | int) -> str:
    return f"¥{float(value):.2f}"


def format_budget(budget_min: float | None, budget_max: float | None) -> str:
    if budget_min is not None and budget_max is not None:
        return f"{format_money(budget_min)}–{format_money(budget_max)}"
    if budget_min is not None:
        return f"{format_money(budget_min)} 起"
    if budget_max is not None:
        return f"{format_money(budget_max)} 以内"
    return "预算未填写"


def target_price_hint(context: AssistantContext) -> str:
    target = context.target
    if target.kind == "item":
        if target.price is None:
            return "价格未填写"
        return f"当前挂牌价 {format_money(target.price)}"
    return f"预算 {format_budget(target.budget_min, target.budget_max)}"


def _target_from_item(item: ItemOut) -> AssistantTarget:
    return AssistantTarget(
        kind="item",
        id=item.id,
        title=item.title,
        category_name=item.category.name,
        condition=item.condition,
        price=item.price,
        original_price=item.original_price,
        location=item.location,
        available_time=item.available_time,
    )


def _target_from_demand(demand: DemandOut) -> AssistantTarget:
    return AssistantTarget(
        kind="demand",
        id=demand.id,
        title=demand.title,
        category_name=demand.category.name,
        condition=demand.condition,
        budget_min=demand.budget_min,
        budget_max=demand.budget_max,
        location=demand.location,
        available_time=demand.acceptable_time,
    )


def load_assistant_context(
    db: Session,
    actor: User,
    *,
    item_id: int | None = None,
    demand_id: int | None = None,
    required: bool = True,
) -> AssistantContext | None:
    """加载商品/求购需求上下文，并判断当前用户相对标的是买家还是卖家。"""
    if item_id is not None and demand_id is not None:
        raise AppError(422, "VALIDATION_ERROR", "商品与求购需求只能指定一个")
    if item_id is None and demand_id is None:
        if required:
            raise AppError(422, "VALIDATION_ERROR", "请选择一个商品或求购需求")
        return None

    if item_id is not None:
        item = item_service.get_item_for_view(db, item_id, actor)
        role = (
            ViewerRole.seller
            if item.seller.id == actor.id
            else ViewerRole.buyer
        )
        return AssistantContext(
            target=_target_from_item(item),
            viewer_role=role,
            category_id=item.category.id,
            description=item.description,
            tags=tuple(item.tags),
            brand=item.brand,
            specification=item.specification,
            quantity=item.quantity,
        )

    demand = demand_service.get_demand_for_view(db, demand_id, actor)
    role = (
        ViewerRole.buyer
        if demand.buyer.id == actor.id
        else ViewerRole.seller
    )
    return AssistantContext(
        target=_target_from_demand(demand),
        viewer_role=role,
        category_id=demand.category.id,
        description=demand.description,
        tags=tuple(demand.tags),
        brand=demand.preferred_brand,
        specification=demand.specification,
        quantity=demand.quantity,
    )
