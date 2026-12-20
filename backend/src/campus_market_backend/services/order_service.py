"""订单、订单内会话与状态流转。"""

from __future__ import annotations

import secrets
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.db.base import utcnow
from campus_market_backend.models import (
    Conversation,
    ConversationRead,
    Demand,
    Item,
    Message,
    MessageImage,
    Order,
    Review,
    User,
)
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.notification import OrderNotificationThread
from campus_market_backend.schemas.order import (
    MessageCreateRequest,
    MessageOut,
    OrderAction,
    OrderActionRequest,
    OrderCreate,
    OrderDemandBrief,
    OrderDetailOut,
    OrderItemBrief,
    OrderMarkReadOut,
    OrderOut,
    OrderPage,
    OrderRole,
    OrderStatus,
)
from campus_market_backend.schemas.review import ReviewOut
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.services import credit_service, operation_log

_PENDING = {OrderStatus.pending.value, OrderStatus.accepted.value}


def _order_options(*, detail: bool = False):
    options = [selectinload(Order.conversation)]
    if detail:
        options = [
            selectinload(Order.conversation)
            .selectinload(Conversation.messages)
            .options(selectinload(Message.images)),
            selectinload(Order.reviews).joinedload(Review.reviewer),
            selectinload(Order.reviews).joinedload(Review.reviewee),
        ]
    return options


def _order_stmt(*, detail: bool = False):
    return (
        select(Order)
        .options(*_order_options(detail=detail))
        .execution_options(populate_existing=True)
    )


def _get_order(db: Session, order_id: int, *, detail: bool = False) -> Order | None:
    return db.scalar(_order_stmt(detail=detail).where(Order.id == order_id))


def _now() -> datetime:
    return utcnow()


def _order_no() -> str:
    return f"CM{_now().strftime('%Y%m%d%H%M%S')}{secrets.token_hex(2).upper()}"


def _space_check(order: Order) -> OrderOut:
    item = order.item
    demand = order.demand
    return OrderOut(
        id=order.id,
        order_no=order.order_no,
        status=OrderStatus(order.status),
        quantity=order.quantity,
        unit_price=float(order.unit_price),
        total_amount=float(order.total_amount),
        trade_location=order.trade_location,
        remark=order.remark,
        cancel_reason=order.cancel_reason,
        item=OrderItemBrief(
            id=item.id,
            title=item.title,
            price=float(item.price),
            condition=item.condition,
            image_urls=item.image_urls,
            status=item.status,
            location=item.location,
        ),
        demand=(
            OrderDemandBrief(
                id=demand.id,
                title=demand.title,
                status=demand.status,
                budget_min=float(demand.budget_min) if demand.budget_min is not None else None,
                budget_max=float(demand.budget_max) if demand.budget_max is not None else None,
            )
            if demand is not None
            else None
        ),
        buyer=UserBrief.model_validate(order.buyer),
        seller=UserBrief.model_validate(order.seller),
        conversation_id=order.conversation.id if order.conversation else None,
        created_at=order.created_at,
        updated_at=order.updated_at,
        accepted_at=order.accepted_at,
        completed_at=order.completed_at,
        canceled_at=order.canceled_at,
    )


def _allowed_actions(order: Order, actor: User) -> list[OrderAction]:
    if actor.id not in (order.buyer_id, order.seller_id):
        return []
    if order.status == OrderStatus.pending.value:
        if actor.id == order.seller_id:
            return [OrderAction.accept, OrderAction.reject]
        return [OrderAction.cancel]
    if order.status == OrderStatus.accepted.value:
        return [OrderAction.complete, OrderAction.cancel]
    return []


def _detail(order: Order, actor: User) -> OrderDetailOut:
    base = _space_check(order).model_dump()
    messages = (
        [MessageOut.model_validate(m) for m in order.conversation.messages]
        if order.conversation
        else []
    )
    reviews = [ReviewOut.model_validate(r) for r in order.reviews]
    return OrderDetailOut(
        **base,
        messages=messages,
        reviews=reviews,
        allowed_actions=_allowed_actions(order, actor),
        reviewed_by_me=any(r.reviewer_id == actor.id for r in order.reviews),
    )


def _can_view(order: Order, actor: User) -> bool:
    return actor.role == "admin" or actor.id in (order.buyer_id, order.seller_id)


def list_orders(
    db: Session,
    actor: User,
    *,
    role: OrderRole | None,
    status: OrderStatus | None,
    page: int,
    page_size: int,
) -> OrderPage:
    conditions = []
    if role == OrderRole.buyer:
        conditions.append(Order.buyer_id == actor.id)
    elif role == OrderRole.seller:
        conditions.append(Order.seller_id == actor.id)
    else:
        conditions.append(or_(Order.buyer_id == actor.id, Order.seller_id == actor.id))
    if status is not None:
        conditions.append(Order.status == status.value)

    total = db.scalar(select(func.count()).select_from(Order).where(*conditions)) or 0
    orders = db.scalars(
        _order_stmt()
        .where(*conditions)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return OrderPage(
        items=[_space_check(order) for order in orders],
        pagination=build_pagination(total, page, page_size),
    )


def get_order_detail(db: Session, order_id: int, actor: User) -> OrderDetailOut:
    order = _get_order(db, order_id, detail=True)
    if order is None or not _can_view(order, actor):
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    return _detail(order, actor)


def _resolve_demand(db: Session, demand_id: int | None, buyer: User) -> Demand | None:
    if demand_id is None:
        return None
    demand = db.get(Demand, demand_id)
    if demand is None:
        raise AppError(404, "DEMAND_NOT_FOUND", "求购需求不存在")
    if demand.buyer_id != buyer.id:
        raise AppError(403, "DEMAND_FORBIDDEN", "只能关联自己的求购需求")
    if demand.status != "open":
        raise AppError(409, "DEMAND_CLOSED", "该求购需求已关闭")
    return demand


def create_order(db: Session, buyer: User, payload: OrderCreate) -> OrderDetailOut:
    item = db.get(Item, payload.item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if item.seller_id == buyer.id:
        raise AppError(400, "ORDER_SELF_ITEM", "不能购买自己发布的商品")
    if item.status != "active":
        raise AppError(409, "ITEM_NOT_AVAILABLE", "商品已下架或暂不可交易")
    if payload.quantity > item.quantity:
        raise AppError(409, "ITEM_STOCK_INSUFFICIENT", "商品库存不足")
    duplicate = db.scalar(
        select(Order.id).where(
            Order.item_id == item.id,
            Order.buyer_id == buyer.id,
            Order.status.in_(list(_PENDING)),
        )
    )
    if duplicate is not None:
        raise AppError(409, "ORDER_DUPLICATE", "该商品已有进行中的订单")
    demand = _resolve_demand(db, payload.demand_id, buyer)

    total_amount = (item.price * payload.quantity).quantize(Decimal("0.01"))
    order = Order(
        order_no=_order_no(),
        item_id=item.id,
        demand_id=demand.id if demand else None,
        buyer_id=buyer.id,
        seller_id=item.seller_id,
        quantity=payload.quantity,
        unit_price=item.price,
        total_amount=total_amount,
        status=OrderStatus.pending.value,
        trade_location=payload.trade_location or item.location,
        remark=payload.remark,
        conversation=Conversation(),
    )
    db.add(order)
    db.flush()
    operation_log.record(
        db,
        actor_id=buyer.id,
        action="order.create",
        target_type="order",
        target_id=order.id,
        summary=f"创建订单 {order.order_no}：{item.title} × {payload.quantity}",
    )
    db.commit()
    created = _get_order(db, order.id, detail=True)
    if created is None:
        raise AppError(500, "ORDER_CREATE_FAILED", "订单创建失败")
    return _detail(created, buyer)


def _assert_participant(order: Order, actor: User) -> None:
    if actor.id not in (order.buyer_id, order.seller_id):
        raise AppError(403, "ORDER_FORBIDDEN", "无权操作该订单")


def _cancel_order(db: Session, order: Order, *, reason: str, actor_id: int | None) -> None:
    order.status = OrderStatus.canceled.value
    order.cancel_reason = reason
    order.canceled_at = _now()
    operation_log.record(
        db,
        actor_id=actor_id,
        action="order.cancel",
        target_type="order",
        target_id=order.id,
        summary=f"订单 {order.order_no} 已取消：{reason}",
    )


def _accept_order(db: Session, order: Order, actor: User) -> None:
    if order.status != OrderStatus.pending.value:
        raise AppError(409, "ORDER_INVALID_STATE", "当前订单状态不能接单")
    item = db.get(Item, order.item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if item.status != "active":
        raise AppError(409, "ITEM_NOT_AVAILABLE", "商品已下架，无法接单")
    if item.quantity < order.quantity:
        raise AppError(409, "ITEM_STOCK_INSUFFICIENT", "商品库存不足")
    now = _now()
    item.quantity -= order.quantity
    if item.quantity <= 0:
        item.quantity = 0
        item.status = "offline"
    order.status = OrderStatus.accepted.value
    order.accepted_at = now
    operation_log.record(
        db,
        actor_id=actor.id,
        action="order.accept",
        target_type="order",
        target_id=order.id,
        summary=f"卖家接受订单 {order.order_no}",
    )
    if item.quantity == 0:
        others = db.scalars(
            select(Order).where(
                Order.item_id == item.id,
                Order.id != order.id,
                Order.status == OrderStatus.pending.value,
            )
        ).all()
        for other in others:
            _cancel_order(
                db,
                other,
                reason="商品库存已售罄，订单自动取消",
                actor_id=actor.id,
            )


def _complete_order(db: Session, order: Order, actor: User) -> None:
    if order.status != OrderStatus.accepted.value:
        raise AppError(409, "ORDER_INVALID_STATE", "只有已接受的订单可以完成")
    order.status = OrderStatus.completed.value
    order.completed_at = _now()
    credit_service.record_order_completed(db, order)
    operation_log.record(
        db,
        actor_id=actor.id,
        action="order.complete",
        target_type="order",
        target_id=order.id,
        summary=f"订单 {order.order_no} 已完成",
    )


def _cancel_accepted_order(db: Session, order: Order, actor: User, reason: str) -> None:
    if order.status != OrderStatus.accepted.value:
        raise AppError(409, "ORDER_INVALID_STATE", "只有已接受的订单可以取消")
    item = db.get(Item, order.item_id)
    if item is not None:
        item.quantity += order.quantity
        if item.status == "offline":
            item.status = "active"
    _cancel_order(db, order, reason=reason, actor_id=actor.id)
    credit_service.record_order_canceled(db, order, reason=reason)


def perform_order_action(
    db: Session,
    order_id: int,
    actor: User,
    payload: OrderActionRequest,
) -> OrderDetailOut:
    order = _get_order(db, order_id)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    _assert_participant(order, actor)
    action = payload.action

    if action == OrderAction.accept:
        if actor.id != order.seller_id:
            raise AppError(403, "ORDER_FORBIDDEN", "只有卖家可以接单")
        _accept_order(db, order, actor)
    elif action == OrderAction.reject:
        if actor.id != order.seller_id:
            raise AppError(403, "ORDER_FORBIDDEN", "只有卖家可以拒绝订单")
        if order.status != OrderStatus.pending.value:
            raise AppError(409, "ORDER_INVALID_STATE", "当前订单状态不能拒绝")
        reason = payload.reason or "卖家未接受订单"
        order.status = OrderStatus.rejected.value
        order.cancel_reason = reason
        order.canceled_at = _now()
        operation_log.record(
            db,
            actor_id=actor.id,
            action="order.reject",
            target_type="order",
            target_id=order.id,
            summary=f"卖家拒绝订单 {order.order_no}：{reason}",
        )
    elif action == OrderAction.cancel:
        if order.status == OrderStatus.pending.value:
            if actor.id != order.buyer_id:
                raise AppError(403, "ORDER_FORBIDDEN", "只有买家可以取消待确认订单")
            reason = payload.reason or "买家取消订单"
            _cancel_order(db, order, reason=reason, actor_id=actor.id)
            credit_service.record_order_canceled(db, order, reason=reason)
        elif order.status == OrderStatus.accepted.value:
            reason = payload.reason or "交易取消"
            _cancel_accepted_order(db, order, actor, reason)
        else:
            raise AppError(409, "ORDER_INVALID_STATE", "当前订单状态不能取消")
    elif action == OrderAction.complete:
        _complete_order(db, order, actor)
    else:
        raise AppError(400, "ORDER_ACTION_INVALID", "不支持的订单操作")

    db.commit()
    updated = _get_order(db, order.id, detail=True)
    if updated is None:
        raise AppError(500, "ORDER_UPDATE_FAILED", "订单更新失败")
    return _detail(updated, actor)


def _conversation_read_map(
    db: Session, actor: User, conversation_ids: list[int]
) -> dict[int, int]:
    if not conversation_ids:
        return {}
    rows = db.execute(
        select(
            ConversationRead.conversation_id,
            ConversationRead.last_read_message_id,
        ).where(
            ConversationRead.user_id == actor.id,
            ConversationRead.conversation_id.in_(conversation_ids),
        )
    ).all()
    return {conversation_id: last_read_id or 0 for conversation_id, last_read_id in rows}


def _conversation_read_pointer(
    db: Session, conversation_id: int, user_id: int, message_id: int
) -> None:
    state = db.scalar(
        select(ConversationRead).where(
            ConversationRead.conversation_id == conversation_id,
            ConversationRead.user_id == user_id,
        )
    )
    if state is None:
        db.add(
            ConversationRead(
                conversation_id=conversation_id,
                user_id=user_id,
                last_read_message_id=message_id,
            )
        )
    elif state.last_read_message_id is None or message_id > state.last_read_message_id:
        state.last_read_message_id = message_id


def _message_preview(message: Message) -> str:
    text = message.content.strip()
    if not text:
        return "[图片]" if message.images else "新消息"
    if len(text) > 60:
        text = f"{text[:60]}…"
    if message.images:
        text = f"{text} [图片]"
    return text


def _counterpart_name(order: Order, actor: User) -> str:
    counterpart = order.seller if actor.id == order.buyer_id else order.buyer
    return counterpart.nickname or counterpart.username or "对方"


def list_unread_notifications(
    db: Session, actor: User
) -> list[OrderNotificationThread]:
    orders = db.scalars(
        _order_stmt(detail=True).where(
            or_(Order.buyer_id == actor.id, Order.seller_id == actor.id)
        )
    ).all()
    read_map = _conversation_read_map(
        db,
        actor,
        [order.conversation.id for order in orders if order.conversation],
    )
    notifications: list[OrderNotificationThread] = []
    for order in orders:
        if order.conversation is None:
            continue
        last_read_id = read_map.get(order.conversation.id, 0)
        unread_messages = [
            message
            for message in order.conversation.messages
            if message.sender_id != actor.id and message.id > last_read_id
        ]
        if not unread_messages:
            continue
        last_unread = unread_messages[-1]
        notifications.append(
            OrderNotificationThread(
                order_id=order.id,
                order_no=order.order_no,
                item_title=order.item.title,
                counterpart_name=_counterpart_name(order, actor),
                unread_count=len(unread_messages),
                last_content=_message_preview(last_unread),
                last_message_at=last_unread.created_at,
            )
        )
    notifications.sort(key=lambda item: item.last_message_at, reverse=True)
    return notifications


def list_messages(db: Session, order_id: int, actor: User) -> list[MessageOut]:
    order = _get_order(db, order_id, detail=True)
    if order is None or not _can_view(order, actor):
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    if order.conversation is None:
        return []
    return [MessageOut.model_validate(m) for m in order.conversation.messages]


def mark_order_read(
    db: Session, order_id: int, actor: User
) -> OrderMarkReadOut:
    order = _get_order(db, order_id, detail=True)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    _assert_participant(order, actor)
    if order.conversation is not None and order.conversation.messages:
        last_id = order.conversation.messages[-1].id
        _conversation_read_pointer(db, order.conversation.id, actor.id, last_id)
        db.commit()
    return OrderMarkReadOut(order_id=order.id, unread_count=0)


def send_message(
    db: Session,
    order_id: int,
    actor: User,
    payload: MessageCreateRequest,
) -> MessageOut:
    order = _get_order(db, order_id)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    _assert_participant(order, actor)
    if order.conversation is None:
        order.conversation = Conversation()
        db.flush()
    message = Message(
        conversation_id=order.conversation.id,
        sender_id=actor.id,
        content=payload.content,
    )
    message.images = [MessageImage(url=url) for url in payload.image_urls]
    db.add(message)
    db.flush()
    _conversation_read_pointer(
        db, order.conversation.id, actor.id, message.id
    )
    db.commit()
    created = db.scalar(
        select(Message)
        .options(
            joinedload(Message.sender),
            selectinload(Message.images),
        )
        .where(Message.id == message.id)
    )
    if created is None:
        raise AppError(500, "MESSAGE_CREATE_FAILED", "消息发送失败")
    return MessageOut.model_validate(created)
