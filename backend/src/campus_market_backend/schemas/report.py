from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    clean_required_text,
    validate_image_urls,
)


class ReportTargetType(str, Enum):
    item = "item"
    demand = "demand"
    user = "user"
    order = "order"


class ReportStatus(str, Enum):
    pending = "pending"
    upheld = "upheld"
    rejected = "rejected"


class ReportAction(str, Enum):
    uphold = "uphold"
    reject = "reject"


class ReportCreate(BaseModel):
    target_type: ReportTargetType
    target_id: int = Field(gt=0)
    reason: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=1, max_length=1000)
    evidence_urls: list[str] = Field(default_factory=list)

    @field_validator("reason", "description")
    @classmethod
    def clean_required(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("evidence_urls")
    @classmethod
    def clean_evidence(cls, value: list[str]) -> list[str]:
        return validate_image_urls(value) or []


class ReportUpdateRequest(BaseModel):
    action: ReportAction
    admin_note: str | None = Field(default=None, max_length=1000)

    @field_validator("admin_note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    target_type: ReportTargetType
    target_id: int
    reporter: UserBrief
    target_user: UserBrief
    reason: str
    description: str
    evidence_urls: list[str]
    status: ReportStatus
    admin_note: str | None = None
    handled_by: UserBrief | None = None
    handled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ReportPage(BaseModel):
    items: list[ReportOut]
    pagination: Pagination
