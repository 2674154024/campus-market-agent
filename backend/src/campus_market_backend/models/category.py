from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from campus_market_backend.db.base import Base

if TYPE_CHECKING:
    from campus_market_backend.models.demand import Demand
    from campus_market_backend.models.item import Item


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    items: Mapped[list["Item"]] = relationship(back_populates="category")
    demands: Mapped[list["Demand"]] = relationship(back_populates="category")
