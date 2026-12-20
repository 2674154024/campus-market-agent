"""管理后台：分类、内容状态、操作日志。"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import Category, Demand, Item, OperationLog, User
from campus_market_backend.schemas.admin import (
    AdminDemandStatusUpdate,
    AdminItemStatusUpdate,
    CategoryCreate,
    CategoryUpdate,
    OperationLogOut,
    OperationLogPage,
)
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.demand import DemandOut, DemandPage, DemandSort, DemandStatus
from campus_market_backend.schemas.item import (
    CategoryOut,
    ItemOut,
    ItemPage,
    ItemSort,
    ItemStatus,
)
from campus_market_backend.services import (
    demand_service,
    item_service,
    operation_log,
)
from campus_market_backend.services.common import like_pattern


def create_category(db: Session, admin: User, payload: CategoryCreate) -> CategoryOut:
    duplicate = db.scalar(
        select(Category.id).where(func.lower(Category.name) == payload.name.lower())
    )
    if duplicate is not None:
        raise AppError(409, "CATEGORY_EXISTS", "分类名称已存在")
    category = Category(
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    db.add(category)
    db.flush()
    operation_log.record(
        db,
        actor_id=admin.id,
        action="admin.category.create",
        target_type="category",
        target_id=category.id,
        summary=f"新增分类「{category.name}」",
    )
    db.commit()
    return CategoryOut.model_validate(category)


def update_category(
    db: Session,
    admin: User,
    category_id: int,
    payload: CategoryUpdate,
) -> CategoryOut:
    category = db.get(Category, category_id)
    if category is None:
        raise AppError(404, "CATEGORY_NOT_FOUND", "分类不存在")
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        duplicate = db.scalar(
            select(Category.id).where(
                func.lower(Category.name) == updates["name"].lower(),
                Category.id != category.id,
            )
        )
        if duplicate is not None:
            raise AppError(409, "CATEGORY_EXISTS", "分类名称已存在")
    for key, value in updates.items():
        if value is not None:
            setattr(category, key, value)
    operation_log.record(
        db,
        actor_id=admin.id,
        action="admin.category.update",
        target_type="category",
        target_id=category.id,
        summary=f"更新分类「{category.name}」",
    )
    db.commit()
    return CategoryOut.model_validate(category)


def delete_category(db: Session, admin: User, category_id: int) -> None:
    category = db.get(Category, category_id)
    if category is None:
        raise AppError(404, "CATEGORY_NOT_FOUND", "分类不存在")
    item_count = db.scalar(select(func.count(Item.id)).where(Item.category_id == category.id)) or 0
    demand_count = (
        db.scalar(select(func.count(Demand.id)).where(Demand.category_id == category.id)) or 0
    )
    if item_count or demand_count:
        raise AppError(409, "CATEGORY_IN_USE", "该分类下仍有商品或需求，无法删除")
    total_categories = db.scalar(select(func.count(Category.id))) or 0
    if total_categories <= 1:
        raise AppError(409, "CATEGORY_LAST", "至少保留一个商品分类")
    name = category.name
    operation_log.record(
        db,
        actor_id=admin.id,
        action="admin.category.delete",
        target_type="category",
        target_id=category.id,
        summary=f"删除分类「{name}」",
    )
    db.delete(category)
    db.commit()


def list_admin_items(
    db: Session,
    *,
    keyword: str | None,
    category_id: int | None,
    status: ItemStatus | None,
    page: int,
    page_size: int,
) -> ItemPage:
    filters: list = []
    item_service._apply_filters(
        filters,
        keyword=keyword,
        category_id=category_id,
        condition=None,
        min_price=None,
        max_price=None,
        location=None,
        status=status,
    )
    return item_service._paginate_items(
        db,
        filters=filters,
        sort=ItemSort.latest,
        page=page,
        page_size=page_size,
    )


def list_admin_demands(
    db: Session,
    *,
    keyword: str | None,
    category_id: int | None,
    status: DemandStatus | None,
    page: int,
    page_size: int,
) -> DemandPage:
    filters: list = []
    demand_service._apply_filters(
        filters,
        keyword=keyword,
        category_id=category_id,
        condition=None,
        min_budget=None,
        max_budget=None,
        location=None,
        status=status,
    )
    return demand_service._paginate_demands(
        db,
        filters=filters,
        sort=DemandSort.latest,
        page=page,
        page_size=page_size,
    )


def set_item_status(
    db: Session,
    admin: User,
    item_id: int,
    payload: AdminItemStatusUpdate,
) -> ItemOut:
    item = item_service._get_item(db, item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if payload.status == ItemStatus.active and item.quantity <= 0:
        raise AppError(409, "ITEM_NO_STOCK", "库存为 0 的商品不能上架")
    item.status = payload.status.value
    operation_log.record(
        db,
        actor_id=admin.id,
        action="admin.item.status",
        target_type="item",
        target_id=item.id,
        summary=f"将商品「{item.title}」状态设为 {item.status}",
    )
    db.commit()
    reloaded = item_service._get_item(db, item_id)
    if reloaded is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    return item_service.serialize_item(reloaded)


def set_demand_status(
    db: Session,
    admin: User,
    demand_id: int,
    payload: AdminDemandStatusUpdate,
) -> DemandOut:
    demand = demand_service._get_demand(db, demand_id)
    if demand is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    demand.status = payload.status.value
    operation_log.record(
        db,
        actor_id=admin.id,
        action="admin.demand.status",
        target_type="demand",
        target_id=demand.id,
        summary=f"将需求「{demand.title}」状态设为 {demand.status}",
    )
    db.commit()
    reloaded = demand_service._get_demand(db, demand_id)
    if reloaded is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    return demand_service.serialize_demand(reloaded)


def list_logs(
    db: Session,
    *,
    action: str | None,
    keyword: str | None,
    page: int,
    page_size: int,
) -> OperationLogPage:
    conditions = []
    if action and action.strip():
        conditions.append(OperationLog.action == action.strip())
    if keyword and keyword.strip():
        pattern = like_pattern(keyword.strip())
        conditions.append(
            or_(
                OperationLog.summary.ilike(pattern, escape="\\"),
                OperationLog.action.ilike(pattern, escape="\\"),
                OperationLog.target_type.ilike(pattern, escape="\\"),
            )
        )
    total = db.scalar(select(func.count(OperationLog.id)).where(*conditions)) or 0
    entries = db.scalars(
        select(OperationLog)
        .where(*conditions)
        .order_by(OperationLog.created_at.desc(), OperationLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return OperationLogPage(
        items=[OperationLogOut.model_validate(entry) for entry in entries],
        pagination=build_pagination(total, page, page_size),
    )
