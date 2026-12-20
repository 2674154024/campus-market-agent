from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import clean_optional_text


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    content: str | None = Field(default=None, max_length=500)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    rating: int
    content: str | None = None
    reviewer: UserBrief
    reviewee: UserBrief
    created_at: datetime


class ReviewPage(BaseModel):
    items: list[ReviewOut]
    pagination: Pagination
    average_rating: float | None = None
