from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from campus_market_backend.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from campus_market_backend.models.user import User


class CreditAccount(TimestampMixin, Base):
    """用户信用账户，保存当前分数与统计。"""

    __tablename__ = "credit_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    completed_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    canceled_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reports_upheld: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reviews_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rating_sum: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    user: Mapped["User"] = relationship(lazy="joined")
    logs: Mapped[list["CreditLog"]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )


class CreditLog(Base):
    """信用分变动记录。"""

    __tablename__ = "credit_logs"
    __table_args__ = (
        Index("ix_credit_logs_user_created_at", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("credit_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    related_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    related_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_after: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    account: Mapped["CreditAccount"] = relationship(back_populates="logs")
