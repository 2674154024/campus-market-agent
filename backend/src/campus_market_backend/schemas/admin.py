from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.demand import DemandStatus
from campus_market_backend.schemas.item import ItemStatus
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    clean_required_text,
)


class AdminItemStatusUpdate(BaseModel):
    status: ItemStatus


class AdminDemandStatusUpdate(BaseModel):
    status: DemandStatus


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int = Field(default=0, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int | None = Field(default=None, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return clean_required_text(value)

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class OperationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: UserBrief | None = None
    action: str
    target_type: str | None = None
    target_id: int | None = None
    summary: str
    detail: dict | None = None
    created_at: datetime


class OperationLogPage(BaseModel):
    items: list[OperationLogOut]
    pagination: Pagination
