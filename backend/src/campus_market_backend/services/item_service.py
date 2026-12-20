from __future__ import annotations

from decimal import Decimal
from enum import Enum

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import Category, Item, User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.item import (
    CategoryOut,
    ItemCondition,
    ItemCreate,
    ItemOut,
    ItemPage,
    ItemSort,
    ItemStatus,
    ItemUpdate,
)
from campus_market_backend.schemas.user import UserBrief, UserRole
from campus_market_backend.services.common import like_pattern

_NON_NULLABLE_UPDATE_FIELDS = {
    "title",
    "description",
    "category_id",
    "price",
    "condition",
    "quantity",
    "tags",
    "image_urls",
    "status",
}


def _item_stmt():
    return select(Item).options(joinedload(Item.category), joinedload(Item.seller))


def _get_item(db: Session, item_id: int) -> Item | None:
    return db.scalar(_item_stmt().where(Item.id == item_id))


def _is_owner_or_admin(item: Item, actor: User) -> bool:
    return item.seller_id == actor.id or actor.role == UserRole.admin.value


def serialize_item(item: Item) -> ItemOut:
    return ItemOut(
        id=item.id,
        title=item.title,
        description=item.description,
        category=CategoryOut.model_validate(item.category),
        price=float(item.price),
        original_price=float(item.original_price) if item.original_price is not None else None,
        condition=ItemCondition(item.condition),
        quantity=item.quantity,
        brand=item.brand,
        specification=item.specification,
        location=item.location,
        available_time=item.available_time,
        tags=list(item.tags or []),
        image_urls=list(item.image_urls or []),
        status=ItemStatus(item.status),
        seller=UserBrief.model_validate(item.seller),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _apply_filters(
    filters: list,
    *,
    keyword: str | None,
    category_id: int | None,
    condition: ItemCondition | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    location: str | None,
    status: ItemStatus | None,
) -> None:
    if keyword and keyword.strip():
        pattern = like_pattern(keyword.strip())
        category_matches = select(Category.id).where(
            or_(
                Category.name.ilike(pattern, escape="\\"),
                Category.description.ilike(pattern, escape="\\"),
            )
        )
        filters.append(
            or_(
                Item.title.ilike(pattern, escape="\\"),
                Item.description.ilike(pattern, escape="\\"),
                Item.brand.ilike(pattern, escape="\\"),
                Item.specification.ilike(pattern, escape="\\"),
                Item.location.ilike(pattern, escape="\\"),
                cast(Item.tags, String).ilike(pattern, escape="\\"),
                Item.category_id.in_(category_matches),
            )
        )
    if category_id is not None:
        filters.append(Item.category_id == category_id)
    if condition is not None:
        filters.append(Item.condition == condition.value)
    if min_price is not None:
        filters.append(Item.price >= min_price)
    if max_price is not None:
        filters.append(Item.price <= max_price)
    if location and location.strip():
        filters.append(Item.location.ilike(like_pattern(location.strip()), escape="\\"))
    if status is not None:
        filters.append(Item.status == status.value)


def _sort_clause(sort: ItemSort) -> tuple:
    if sort == ItemSort.price_asc:
        return (Item.price.asc(), Item.id.desc())
    if sort == ItemSort.price_desc:
        return (Item.price.desc(), Item.id.desc())
    return (Item.created_at.desc(), Item.id.desc())


def _paginate_items(
    db: Session,
    *,
    filters: list,
    sort: ItemSort,
    page: int,
    page_size: int,
) -> ItemPage:
    if page < 1:
        raise AppError(422, "VALIDATION_ERROR", "page 必须大于等于 1")
    total = db.scalar(select(func.count(Item.id)).where(*filters)) or 0
    items = db.scalars(
        _item_stmt()
        .where(*filters)
        .order_by(*_sort_clause(sort))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ItemPage(
        items=[serialize_item(item) for item in items],
        pagination=build_pagination(total=total, page=page, page_size=page_size),
    )


def list_public_items(
    db: Session,
    *,
    keyword: str | None,
    category_id: int | None,
    condition: ItemCondition | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    location: str | None,
    sort: ItemSort,
    page: int,
    page_size: int,
) -> ItemPage:
    filters: list = [Item.status == ItemStatus.active.value]
    _apply_filters(
        filters,
        keyword=keyword,
        category_id=category_id,
        condition=condition,
        min_price=min_price,
        max_price=max_price,
        location=location,
        status=None,
    )
    return _paginate_items(db, filters=filters, sort=sort, page=page, page_size=page_size)


def list_owner_items(
    db: Session,
    *,
    seller_id: int,
    status: ItemStatus | None,
    page: int,
    page_size: int,
) -> ItemPage:
    filters: list = [Item.seller_id == seller_id]
    _apply_filters(
        filters,
        keyword=None,
        category_id=None,
        condition=None,
        min_price=None,
        max_price=None,
        location=None,
        status=status,
    )
    return _paginate_items(db, filters=filters, sort=ItemSort.latest, page=page, page_size=page_size)


def get_item_for_view(db: Session, item_id: int, actor: User | None) -> ItemOut:
    item = _get_item(db, item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if item.status != ItemStatus.active.value and not (actor and _is_owner_or_admin(item, actor)):
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    return serialize_item(item)


def _get_item_for_edit(db: Session, item_id: int, actor: User) -> Item:
    item = _get_item(db, item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if item.status != ItemStatus.active.value and not _is_owner_or_admin(item, actor):
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if not _is_owner_or_admin(item, actor):
        raise AppError(403, "ITEM_FORBIDDEN", "没有权限修改该商品")
    return item


def create_item(db: Session, seller: User, payload: ItemCreate) -> ItemOut:
    category = db.get(Category, payload.category_id)
    if category is None:
        raise AppError(400, "CATEGORY_NOT_FOUND", "商品分类不存在")

    item = Item(
        title=payload.title,
        description=payload.description,
        category_id=category.id,
        price=payload.price,
        original_price=payload.original_price,
        condition=payload.condition.value,
        quantity=payload.quantity,
        brand=payload.brand,
        specification=payload.specification,
        location=payload.location,
        available_time=payload.available_time,
        tags=list(payload.tags),
        image_urls=list(payload.image_urls),
        status=ItemStatus.active.value,
        seller_id=seller.id,
    )
    db.add(item)
    db.commit()
    loaded = _get_item(db, item.id)
    if loaded is None:
        raise AppError(500, "ITEM_CREATE_FAILED", "商品创建失败")
    return serialize_item(loaded)


def update_item(db: Session, item_id: int, actor: User, payload: ItemUpdate) -> ItemOut:
    item = _get_item_for_edit(db, item_id, actor)
    updates = payload.model_dump(exclude_unset=True)

    for key in _NON_NULLABLE_UPDATE_FIELDS:
        if key in updates and updates[key] is None:
            raise AppError(422, "VALIDATION_ERROR", f"{key} 不能为空")

    if "category_id" in updates and db.get(Category, updates["category_id"]) is None:
        raise AppError(400, "CATEGORY_NOT_FOUND", "商品分类不存在")

    for key, value in updates.items():
        if isinstance(value, Enum):
            value = value.value
        setattr(item, key, value)

    db.commit()
    loaded = _get_item(db, item.id)
    if loaded is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    return serialize_item(loaded)
