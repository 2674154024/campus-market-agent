from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from campus_market_backend.schemas.agent import AgentTrace
from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.item import CategoryOut, ItemCondition
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    clean_required_text,
    validate_tags,
)


class DemandStatus(str, Enum):
    open = "open"
    closed = "closed"


class DemandSort(str, Enum):
    latest = "latest"
    budget_asc = "budget_asc"
    budget_desc = "budget_desc"


class ParseSource(str, Enum):
    manual = "manual"
    rule = "rule"
    llm = "llm"


class DemandParseMeta(BaseModel):
    confidence: dict[str, float] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)

    @field_validator("confidence")
    @classmethod
    def clean_confidence(cls, value: dict[str, float]) -> dict[str, float]:
        cleaned: dict[str, float] = {}
        for raw_key, raw_score in value.items():
            key = str(raw_key).strip()
            if not key or len(key) > 40:
                continue
            try:
                score = float(raw_score)
            except (TypeError, ValueError):
                continue
            cleaned[key] = max(0.0, min(1.0, score))
        return cleaned

    @field_validator("missing_fields")
    @classmethod
    def clean_missing_fields(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            field = str(item).strip()
            if field and field not in cleaned:
                cleaned.append(field)
        return cleaned[:20]

    @field_validator("follow_up_questions")
    @classmethod
    def clean_follow_up_questions(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            question = str(item).strip()
            if question and question not in cleaned:
                cleaned.append(question)
        return cleaned[:3]


class DemandDraft(BaseModel):
    title: str | None = Field(default=None, max_length=100)
    category_id: int | None = Field(default=None, gt=0)
    category_name: str | None = None
    preferred_brand: str | None = Field(default=None, max_length=50)
    specification: str | None = Field(default=None, max_length=100)
    condition: ItemCondition | None = None
    budget_min: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    budget_max: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    quantity: int = Field(default=1, ge=1, le=99)
    location: str | None = Field(default=None, max_length=100)
    acceptable_time: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list)

    @field_validator("title", "preferred_brand", "specification", "location", "acceptable_time")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned = validate_tags(value)
        return cleaned or []

    @model_validator(mode="after")
    def validate_budget_range(self) -> "DemandDraft":
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("预算下限不能高于上限")
        return self


class DemandParseRequest(BaseModel):
    text: str = Field(min_length=2, max_length=4000)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return clean_required_text(value)


class DemandParseResult(BaseModel):
    draft: DemandDraft
    parser: ParseSource
    confidence: dict[str, float] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    agent_trace: AgentTrace | None = None


class DemandCreate(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=1, max_length=4000)
    category_id: int = Field(gt=0)
    preferred_brand: str | None = Field(default=None, max_length=50)
    specification: str | None = Field(default=None, max_length=100)
    condition: ItemCondition | None = None
    budget_min: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    budget_max: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    quantity: int = Field(default=1, ge=1, le=99)
    location: str | None = Field(default=None, max_length=100)
    acceptable_time: str | None = Field(default=None, max_length=100)
    tags: list[str] = Field(default_factory=list)
    parse_source: ParseSource = ParseSource.manual
    parse_meta: DemandParseMeta | None = None

    @field_validator("title", "description")
    @classmethod
    def clean_required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("preferred_brand", "specification", "location", "acceptable_time")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned = validate_tags(value)
        return cleaned or []

    @model_validator(mode="after")
    def validate_budget_range(self) -> "DemandCreate":
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("预算下限不能高于上限")
        return self


class DemandUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    category_id: int | None = Field(default=None, gt=0)
    preferred_brand: str | None = Field(default=None, max_length=50)
    specification: str | None = Field(default=None, max_length=100)
    condition: ItemCondition | None = None
    budget_min: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    budget_max: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    quantity: int | None = Field(default=None, ge=1, le=99)
    location: str | None = Field(default=None, max_length=100)
    acceptable_time: str | None = Field(default=None, max_length=100)
    tags: list[str] | None = None
    status: DemandStatus | None = None
    parse_source: ParseSource | None = None
    parse_meta: DemandParseMeta | None = None

    @field_validator("title", "description")
    @classmethod
    def clean_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return clean_required_text(value)

    @field_validator("preferred_brand", "specification", "location", "acceptable_time")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        return validate_tags(value)

    @model_validator(mode="after")
    def validate_budget_range(self) -> "DemandUpdate":
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("预算下限不能高于上限")
        return self


class DemandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: CategoryOut
    preferred_brand: str | None = None
    specification: str | None = None
    condition: ItemCondition | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    quantity: int
    location: str | None = None
    acceptable_time: str | None = None
    tags: list[str]
    status: DemandStatus
    parse_source: ParseSource
    parse_meta: DemandParseMeta | None = None
    buyer: UserBrief
    created_at: datetime
    updated_at: datetime


class DemandPage(BaseModel):
    items: list[DemandOut]
    pagination: Pagination
