from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from campus_market_backend.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from campus_market_backend.models.item import Item
    from campus_market_backend.models.user import User


class ChatThread(TimestampMixin, Base):
    """商品售前咨询会话：每位买家对同一商品只保留一条会话。"""

    __tablename__ = "chat_threads"
    __table_args__ = (
        UniqueConstraint("item_id", "buyer_id", name="uq_chat_thread_item_buyer"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    buyer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    seller_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    item: Mapped["Item"] = relationship(lazy="joined")
    buyer: Mapped["User"] = relationship(
        foreign_keys=[buyer_id],
        lazy="joined",
    )
    seller: Mapped["User"] = relationship(
        foreign_keys=[seller_id],
        lazy="joined",
    )
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="ChatMessage.id",
    )


class ChatMessage(Base):
    """售前咨询会话内的消息。"""

    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_thread_created_at", "thread_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(
        ForeignKey("chat_threads.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    thread: Mapped["ChatThread"] = relationship(back_populates="messages")
    sender: Mapped["User"] = relationship(lazy="joined")
    images: Mapped[list["ChatMessageImage"]] = relationship(
        back_populates="message",
        cascade="all, delete-orphan",
        order_by="ChatMessageImage.id",
    )

    @property
    def image_urls(self) -> list[str]:
        return [image.url for image in self.images]


class ChatMessageImage(Base):
    """售前咨询消息中的图片，保存上传接口返回的站内地址。"""

    __tablename__ = "chat_message_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)

    message: Mapped["ChatMessage"] = relationship(back_populates="images")


class ChatThreadRead(Base):
    """记录当前用户在某条售前会话中已读到的最后一条消息。"""

    __tablename__ = "chat_thread_reads"
    __table_args__ = (
        UniqueConstraint(
            "thread_id", "user_id", name="uq_chat_thread_reads_thread_user"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(
        ForeignKey("chat_threads.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    last_read_message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"),
        nullable=True,
    )
