from __future__ import annotations

from decimal import Decimal
from enum import Enum

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import Category, Demand, User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.demand import (
    DemandCreate,
    DemandOut,
    DemandPage,
    DemandParseMeta,
    DemandSort,
    DemandStatus,
    DemandUpdate,
    ParseSource,
)
from campus_market_backend.schemas.item import CategoryOut, ItemCondition
from campus_market_backend.schemas.user import UserBrief, UserRole
from campus_market_backend.services.common import like_pattern

_NON_NULLABLE_UPDATE_FIELDS = {
    "title",
    "description",
    "category_id",
    "quantity",
    "tags",
    "status",
    "parse_source",
}


def _demand_stmt():
    return select(Demand).options(joinedload(Demand.category), joinedload(Demand.buyer))


def _get_demand(db: Session, demand_id: int) -> Demand | None:
    return db.scalar(_demand_stmt().where(Demand.id == demand_id))


def _is_owner_or_admin(demand: Demand, actor: User) -> bool:
    return demand.buyer_id == actor.id or actor.role == UserRole.admin.value


def serialize_demand(demand: Demand) -> DemandOut:
    parse_meta = (
        DemandParseMeta.model_validate(demand.parse_meta)
        if demand.parse_meta
        else None
    )
    return DemandOut(
        id=demand.id,
        title=demand.title,
        description=demand.description,
        category=CategoryOut.model_validate(demand.category),
        preferred_brand=demand.preferred_brand,
        specification=demand.specification,
        condition=ItemCondition(demand.condition) if demand.condition else None,
        budget_min=float(demand.budget_min) if demand.budget_min is not None else None,
        budget_max=float(demand.budget_max) if demand.budget_max is not None else None,
        quantity=demand.quantity,
        location=demand.location,
        acceptable_time=demand.acceptable_time,
        tags=list(demand.tags or []),
        status=DemandStatus(demand.status),
        parse_source=ParseSource(demand.parse_source),
        parse_meta=parse_meta,
        buyer=UserBrief.model_validate(demand.buyer),
        created_at=demand.created_at,
        updated_at=demand.updated_at,
    )


def _apply_filters(
    filters: list,
    *,
    keyword: str | None,
    category_id: int | None,
    condition: ItemCondition | None,
    min_budget: Decimal | None,
    max_budget: Decimal | None,
    location: str | None,
    status: DemandStatus | None,
) -> None:
    if keyword and keyword.strip():
        pattern = like_pattern(keyword.strip())
        filters.append(
            or_(
                Demand.title.ilike(pattern, escape="\\"),
                Demand.description.ilike(pattern, escape="\\"),
                Demand.preferred_brand.ilike(pattern, escape="\\"),
                Demand.specification.ilike(pattern, escape="\\"),
                Demand.location.ilike(pattern, escape="\\"),
                cast(Demand.tags, String).ilike(pattern, escape="\\"),
            )
        )
    if category_id is not None:
        filters.append(Demand.category_id == category_id)
    if condition is not None:
        filters.append(Demand.condition == condition.value)
    if min_budget is not None:
        # 需求预算区间与筛选区间有交集；缺失的上/下限视为开放边界
        filters.append(
            func.coalesce(Demand.budget_max, Decimal("99999999.99")) >= min_budget
        )
    if max_budget is not None:
        filters.append(
            func.coalesce(Demand.budget_min, Decimal("0")) <= max_budget
        )
    if location and location.strip():
        filters.append(Demand.location.ilike(like_pattern(location.strip()), escape="\\"))
    if status is not None:
        filters.append(Demand.status == status.value)


def _sort_clause(sort: DemandSort) -> tuple:
    if sort == DemandSort.budget_asc:
        return (
            func.coalesce(Demand.budget_min, Demand.budget_max, Decimal("99999999.99")).asc(),
            Demand.id.desc(),
        )
    if sort == DemandSort.budget_desc:
        return (
            func.coalesce(Demand.budget_max, Demand.budget_min, Decimal("0")).desc(),
            Demand.id.desc(),
        )
    return (Demand.created_at.desc(), Demand.id.desc())


def _paginate_demands(
    db: Session,
    *,
    filters: list,
    sort: DemandSort,
    page: int,
    page_size: int,
) -> DemandPage:
    if page < 1:
        raise AppError(422, "VALIDATION_ERROR", "page 必须大于等于 1")
    total = db.scalar(select(func.count(Demand.id)).where(*filters)) or 0
    demands = db.scalars(
        _demand_stmt()
        .where(*filters)
        .order_by(*_sort_clause(sort))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return DemandPage(
        items=[serialize_demand(demand) for demand in demands],
        pagination=build_pagination(total=total, page=page, page_size=page_size),
    )


def list_public_demands(
    db: Session,
    *,
    keyword: str | None,
    category_id: int | None,
    condition: ItemCondition | None,
    min_budget: Decimal | None,
    max_budget: Decimal | None,
    location: str | None,
    sort: DemandSort,
    page: int,
    page_size: int,
) -> DemandPage:
    filters: list = [Demand.status == DemandStatus.open.value]
    _apply_filters(
        filters,
        keyword=keyword,
        category_id=category_id,
        condition=condition,
        min_budget=min_budget,
        max_budget=max_budget,
        location=location,
        status=None,
    )
    return _paginate_demands(db, filters=filters, sort=sort, page=page, page_size=page_size)


def list_owner_demands(
    db: Session,
    *,
    buyer_id: int,
    status: DemandStatus | None,
    page: int,
    page_size: int,
) -> DemandPage:
    filters: list = [Demand.buyer_id == buyer_id]
    _apply_filters(
        filters,
        keyword=None,
        category_id=None,
        condition=None,
        min_budget=None,
        max_budget=None,
        location=None,
        status=status,
    )
    return _paginate_demands(db, filters=filters, sort=DemandSort.latest, page=page, page_size=page_size)


def get_demand_for_view(db: Session, demand_id: int, actor: User | None) -> DemandOut:
    demand = _get_demand(db, demand_id)
    if demand is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    if demand.status != DemandStatus.open.value and not (
        actor and _is_owner_or_admin(demand, actor)
    ):
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    return serialize_demand(demand)


def _get_demand_for_edit(db: Session, demand_id: int, actor: User) -> Demand:
    demand = _get_demand(db, demand_id)
    if demand is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    if demand.status != DemandStatus.open.value and not _is_owner_or_admin(demand, actor):
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    if not _is_owner_or_admin(demand, actor):
        raise AppError(403, "DEMAND_FORBIDDEN", "没有权限修改该需求")
    return demand


def create_demand(db: Session, buyer: User, payload: DemandCreate) -> DemandOut:
    category = db.get(Category, payload.category_id)
    if category is None:
        raise AppError(400, "CATEGORY_NOT_FOUND", "商品分类不存在")

    demand = Demand(
        title=payload.title,
        description=payload.description,
        category_id=category.id,
        preferred_brand=payload.preferred_brand,
        specification=payload.specification,
        condition=payload.condition.value if payload.condition else None,
        budget_min=payload.budget_min,
        budget_max=payload.budget_max,
        quantity=payload.quantity,
        location=payload.location,
        acceptable_time=payload.acceptable_time,
        tags=list(payload.tags),
        status=DemandStatus.open.value,
        parse_source=payload.parse_source.value,
        parse_meta=payload.parse_meta.model_dump() if payload.parse_meta else None,
        buyer_id=buyer.id,
    )
    db.add(demand)
    db.commit()
    loaded = _get_demand(db, demand.id)
    if loaded is None:
        raise AppError(500, "DEMAND_CREATE_FAILED", "求购需求创建失败")
    return serialize_demand(loaded)


def update_demand(
    db: Session,
    demand_id: int,
    actor: User,
    payload: DemandUpdate,
) -> DemandOut:
    demand = _get_demand_for_edit(db, demand_id, actor)
    updates = payload.model_dump(exclude_unset=True)

    for key in _NON_NULLABLE_UPDATE_FIELDS:
        if key in updates and updates[key] is None:
            raise AppError(422, "VALIDATION_ERROR", f"{key} 不能为空")

    if "category_id" in updates and db.get(Category, updates["category_id"]) is None:
        raise AppError(400, "CATEGORY_NOT_FOUND", "商品分类不存在")

    for key, value in updates.items():
        if isinstance(value, Enum):
            value = value.value
        setattr(demand, key, value)

    if (
        demand.budget_min is not None
        and demand.budget_max is not None
        and demand.budget_min > demand.budget_max
    ):
        db.rollback()
        raise AppError(422, "VALIDATION_ERROR", "预算下限不能高于上限")

    db.commit()
    loaded = _get_demand(db, demand.id)
    if loaded is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    return serialize_demand(loaded)
