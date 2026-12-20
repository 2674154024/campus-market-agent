from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.db.base import utcnow
from campus_market_backend.models import (
    ChatMessage,
    ChatMessageImage,
    ChatThread,
    ChatThreadRead,
    Item,
    User,
)
from campus_market_backend.schemas.chat import (
    ChatItemBrief,
    ChatMarkReadOut,
    ChatMessageCreateRequest,
    ChatMessageOut,
    ChatThreadCreate,
    ChatThreadDetailOut,
    ChatThreadOut,
)
from campus_market_backend.schemas.notification import ChatNotificationThread
from campus_market_backend.schemas.user import UserBrief


def _thread_stmt():
    return select(ChatThread).options(
        joinedload(ChatThread.item),
        joinedload(ChatThread.buyer),
        joinedload(ChatThread.seller),
        selectinload(ChatThread.messages).options(
            joinedload(ChatMessage.sender),
            selectinload(ChatMessage.images),
        ),
    )


def _last_read_map(
    db: Session, actor: User, thread_ids: list[int]
) -> dict[int, int]:
    if not thread_ids:
        return {}
    rows = db.execute(
        select(ChatThreadRead.thread_id, ChatThreadRead.last_read_message_id).where(
            ChatThreadRead.user_id == actor.id,
            ChatThreadRead.thread_id.in_(thread_ids),
        )
    ).all()
    return {thread_id: last_read_id or 0 for thread_id, last_read_id in rows}


def _unread_count(thread: ChatThread, actor: User, last_read_id: int) -> int:
    return sum(
        1
        for message in thread.messages
        if message.sender_id != actor.id and message.id > last_read_id
    )


def _read_pointer(
    db: Session, thread_id: int, user_id: int, message_id: int
) -> None:
    state = db.scalar(
        select(ChatThreadRead).where(
            ChatThreadRead.thread_id == thread_id,
            ChatThreadRead.user_id == user_id,
        )
    )
    if state is None:
        db.add(
            ChatThreadRead(
                thread_id=thread_id,
                user_id=user_id,
                last_read_message_id=message_id,
            )
        )
    elif state.last_read_message_id is None or message_id > state.last_read_message_id:
        state.last_read_message_id = message_id


def _preview(content: str, has_images: bool) -> str:
    text = content.strip()
    if not text:
        return "[图片]" if has_images else "新消息"
    if len(text) > 60:
        text = f"{text[:60]}…"
    if has_images:
        text = f"{text} [图片]"
    return text


def _thread_data(thread: ChatThread, actor: User, unread_count: int = 0) -> dict:
    counterpart = thread.seller if actor.id == thread.buyer_id else thread.buyer
    last_message = thread.messages[-1] if thread.messages else None
    return {
        "id": thread.id,
        "item": ChatItemBrief.model_validate(thread.item),
        "buyer": UserBrief.model_validate(thread.buyer),
        "seller": UserBrief.model_validate(thread.seller),
        "counterpart": UserBrief.model_validate(counterpart),
        "last_message": (
            ChatMessageOut.model_validate(last_message) if last_message else None
        ),
        "unread_count": unread_count,
        "created_at": thread.created_at,
        "updated_at": thread.updated_at,
    }


def _thread_out(
    thread: ChatThread, actor: User, unread_count: int = 0
) -> ChatThreadOut:
    return ChatThreadOut(**_thread_data(thread, actor, unread_count))


def _thread_detail(
    thread: ChatThread, actor: User, unread_count: int = 0
) -> ChatThreadDetailOut:
    messages = [ChatMessageOut.model_validate(message) for message in thread.messages]
    return ChatThreadDetailOut(
        **_thread_data(thread, actor, unread_count), messages=messages
    )


def _get_participant_thread(db: Session, thread_id: int, actor: User) -> ChatThread:
    thread = db.scalar(_thread_stmt().where(ChatThread.id == thread_id))
    if thread is None or actor.id not in (thread.buyer_id, thread.seller_id):
        raise AppError(404, "CHAT_NOT_FOUND", "会话不存在")
    return thread


def start_thread(
    db: Session,
    actor: User,
    payload: ChatThreadCreate,
) -> ChatThreadDetailOut:
    item = db.get(Item, payload.item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", "商品不存在")
    if item.seller_id == actor.id:
        raise AppError(400, "CHAT_SELF_ITEM", "不能联系自己发布的商品")

    thread = db.scalar(
        _thread_stmt().where(
            ChatThread.item_id == item.id,
            ChatThread.buyer_id == actor.id,
        )
    )
    if thread is None:
        thread = ChatThread(
            item_id=item.id,
            buyer_id=actor.id,
            seller_id=item.seller_id,
        )
        db.add(thread)
        db.commit()
        thread = db.scalar(_thread_stmt().where(ChatThread.id == thread.id))
        if thread is None:
            raise AppError(500, "CHAT_CREATE_FAILED", "会话创建失败")
    read_map = _last_read_map(db, actor, [thread.id])
    unread = _unread_count(thread, actor, read_map.get(thread.id, 0))
    return _thread_detail(thread, actor, unread)


def _threads_for_actor(db: Session, actor: User) -> list[ChatThread]:
    return db.scalars(
        _thread_stmt()
        .where(
            (ChatThread.buyer_id == actor.id) | (ChatThread.seller_id == actor.id)
        )
        .order_by(ChatThread.updated_at.desc(), ChatThread.id.desc())
    ).all()


def list_threads(db: Session, actor: User) -> list[ChatThreadOut]:
    threads = _threads_for_actor(db, actor)
    read_map = _last_read_map(db, actor, [thread.id for thread in threads])
    return [
        _thread_out(
            thread,
            actor,
            _unread_count(thread, actor, read_map.get(thread.id, 0)),
        )
        for thread in threads
    ]


def list_unread_notifications(
    db: Session, actor: User
) -> list[ChatNotificationThread]:
    threads = _threads_for_actor(db, actor)
    read_map = _last_read_map(db, actor, [thread.id for thread in threads])
    notifications: list[ChatNotificationThread] = []
    for thread in threads:
        last_read_id = read_map.get(thread.id, 0)
        unread_messages = [
            message
            for message in thread.messages
            if message.sender_id != actor.id and message.id > last_read_id
        ]
        if not unread_messages:
            continue
        last_unread = unread_messages[-1]
        counterpart = thread.seller if actor.id == thread.buyer_id else thread.buyer
        notifications.append(
            ChatNotificationThread(
                thread_id=thread.id,
                item_title=thread.item.title,
                counterpart_name=(
                    counterpart.nickname or counterpart.username or "对方"
                ),
                unread_count=len(unread_messages),
                last_content=_preview(last_unread.content, bool(last_unread.images)),
                last_message_at=last_unread.created_at,
            )
        )
    return notifications


def get_thread_detail(db: Session, thread_id: int, actor: User) -> ChatThreadDetailOut:
    thread = _get_participant_thread(db, thread_id, actor)
    read_map = _last_read_map(db, actor, [thread.id])
    return _thread_detail(
        thread,
        actor,
        _unread_count(thread, actor, read_map.get(thread.id, 0)),
    )


def mark_thread_read(
    db: Session, thread_id: int, actor: User
) -> ChatMarkReadOut:
    thread = _get_participant_thread(db, thread_id, actor)
    if thread.messages:
        _read_pointer(db, thread.id, actor.id, thread.messages[-1].id)
        db.commit()
    return ChatMarkReadOut(thread_id=thread.id, unread_count=0)


def send_message(
    db: Session,
    thread_id: int,
    actor: User,
    payload: ChatMessageCreateRequest,
) -> ChatMessageOut:
    thread = _get_participant_thread(db, thread_id, actor)
    message = ChatMessage(
        thread_id=thread.id,
        sender_id=actor.id,
        content=payload.content,
    )
    message.images = [ChatMessageImage(url=url) for url in payload.image_urls]
    db.add(message)
    db.flush()
    _read_pointer(db, thread.id, actor.id, message.id)
    thread.updated_at = utcnow()
    db.commit()
    created = db.scalar(
        select(ChatMessage)
        .options(
            joinedload(ChatMessage.sender),
            selectinload(ChatMessage.images),
        )
        .where(ChatMessage.id == message.id)
    )
    if created is None:
        raise AppError(500, "CHAT_MESSAGE_CREATE_FAILED", "消息发送失败")
    return ChatMessageOut.model_validate(created)
