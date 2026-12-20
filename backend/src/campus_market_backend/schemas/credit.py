from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from campus_market_backend.schemas.user import UserBrief


class CreditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    delta: int
    reason: str
    category: str
    related_type: str | None = None
    related_id: int | None = None
    score_after: int
    created_at: datetime


class CreditSummary(BaseModel):
    user: UserBrief
    score: int
    level: str
    completed_orders: int
    canceled_orders: int
    reports_upheld: int
    reviews_received: int
    average_rating: float | None = None
    updated_at: datetime | None = None


class CreditDetail(CreditSummary):
    logs: list[CreditLogOut] = []
