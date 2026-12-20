from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ChatNotificationThread(BaseModel):
    thread_id: int
    item_title: str
    counterpart_name: str
    unread_count: int
    last_content: str
    last_message_at: datetime | None = None


class OrderNotificationThread(BaseModel):
    order_id: int
    order_no: str
    item_title: str
    counterpart_name: str
    unread_count: int
    last_content: str
    last_message_at: datetime | None = None


class NotificationSummary(BaseModel):
    chat_unread_total: int = 0
    order_unread_total: int = 0
    chat_threads: list[ChatNotificationThread] = Field(default_factory=list)
    order_conversations: list[OrderNotificationThread] = Field(default_factory=list)
