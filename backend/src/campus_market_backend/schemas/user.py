from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.validators import (
    clean_optional_text,
    validate_avatar_url,
    validate_password,
)


class UserRole(str, Enum):
    student = "student"
    admin = "admin"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    nickname: str
    phone: str | None = None
    student_id: str | None = None
    campus: str | None = None
    avatar_url: str | None = None
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    nickname: str
    avatar_url: str | None = None
    campus: str | None = None


class UserUpdate(BaseModel):
    nickname: str | None = Field(default=None, min_length=2, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    student_id: str | None = Field(default=None, max_length=30)
    campus: str | None = Field(default=None, max_length=100)
    avatar_url: str | None = Field(default=None, max_length=500)

    @field_validator("nickname")
    @classmethod
    def clean_nickname(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("phone", "student_id", "campus")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("avatar_url")
    @classmethod
    def clean_avatar_url(cls, value: str | None) -> str | None:
        return validate_avatar_url(value)


class UserStatusUpdate(BaseModel):
    is_active: bool


class PasswordChange(BaseModel):
    old_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return validate_password(value)


class UserPage(BaseModel):
    users: list[UserOut]
    pagination: Pagination
