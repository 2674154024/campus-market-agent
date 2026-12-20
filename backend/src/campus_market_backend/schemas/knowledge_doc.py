from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    clean_required_text,
)


class KnowledgeDocStatus(str, Enum):
    published = "published"
    draft = "draft"


class KnowledgeDocCreate(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=2, max_length=50)
    content: str = Field(min_length=1, max_length=20000)
    status: KnowledgeDocStatus = KnowledgeDocStatus.published

    @field_validator("title", "category", "content")
    @classmethod
    def clean_required(cls, value: str) -> str:
        return clean_required_text(value)


class KnowledgeDocUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    category: str | None = Field(default=None, min_length=2, max_length=50)
    content: str | None = Field(default=None, min_length=1, max_length=20000)
    status: KnowledgeDocStatus | None = None

    @field_validator("title", "category", "content")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return clean_optional_text(value)


class KnowledgeDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    content: str
    status: KnowledgeDocStatus
    author: UserBrief | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocPage(BaseModel):
    items: list[KnowledgeDocOut]
    pagination: Pagination
