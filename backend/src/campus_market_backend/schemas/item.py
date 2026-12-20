from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from campus_market_backend.schemas.agent import AgentTrace
from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    clean_required_text,
    validate_image_urls,
    validate_tags,
)


class ItemCondition(str, Enum):
    new = "new"
    like_new = "like_new"
    good = "good"
    fair = "fair"


class ItemStatus(str, Enum):
    active = "active"
    offline = "offline"


class ItemSort(str, Enum):
    latest = "latest"
    price_asc = "price_asc"
    price_desc = "price_desc"


class ItemParseSource(str, Enum):
    manual = "manual"
    rule = "rule"
    llm = "llm"


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    sort_order: int


class ItemCreate(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=1, max_length=4000)
    category_id: int = Field(gt=0)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    original_price: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    condition: ItemCondition = ItemCondition.good
    quantity: int = Field(default=1, ge=1, le=99)
    brand: str | None = Field(default=None, max_length=50)
    specification: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=100)
    available_time: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)

    @field_validator("title", "description")
    @classmethod
    def clean_required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("brand", "specification", "location", "available_time")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned = validate_tags(value)
        return cleaned or []

    @field_validator("image_urls")
    @classmethod
    def clean_image_urls(cls, value: list[str]) -> list[str]:
        cleaned = validate_image_urls(value)
        return cleaned or []


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    category_id: int | None = Field(default=None, gt=0)
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    original_price: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    condition: ItemCondition | None = None
    quantity: int | None = Field(default=None, ge=1, le=99)
    brand: str | None = Field(default=None, max_length=50)
    specification: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=100)
    available_time: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = None
    image_urls: list[str] | None = None
    status: ItemStatus | None = None

    @field_validator("title", "description")
    @classmethod
    def clean_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return clean_required_text(value)

    @field_validator("brand", "specification", "location", "available_time")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        return validate_tags(value)

    @field_validator("image_urls")
    @classmethod
    def clean_image_urls(cls, value: list[str] | None) -> list[str] | None:
        return validate_image_urls(value)


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: CategoryOut
    price: float
    original_price: float | None = None
    condition: ItemCondition
    quantity: int
    brand: str | None = None
    specification: str | None = None
    location: str | None = None
    available_time: str | None = None
    tags: list[str]
    image_urls: list[str]
    status: ItemStatus
    seller: UserBrief
    created_at: datetime
    updated_at: datetime


class ItemPage(BaseModel):
    items: list[ItemOut]
    pagination: Pagination


class ItemDraft(BaseModel):
    title: str
    description: str
    category_id: int | None = None
    category_name: str | None = None
    price: Decimal | None = None
    original_price: Decimal | None = None
    condition: ItemCondition | None = None
    quantity: int = 1
    brand: str | None = None
    specification: str | None = None
    location: str | None = None
    available_time: str | None = None
    tags: list[str] = Field(default_factory=list)

    @field_validator("brand", "specification", "location", "available_time", "category_name")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned = validate_tags(value)
        return cleaned or []


class ItemParseRequest(BaseModel):
    text: str = Field(min_length=2, max_length=4000)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return clean_required_text(value)


class ItemParseResult(BaseModel):
    draft: ItemDraft
    parser: ItemParseSource
    confidence: dict[str, float] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    agent_trace: AgentTrace | None = None
