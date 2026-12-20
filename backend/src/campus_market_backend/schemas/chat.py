from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from campus_market_backend.schemas.item import ItemCondition, ItemStatus
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_message_content,
    validate_message_image_urls,
)


class ChatThreadCreate(BaseModel):
    item_id: int = Field(gt=0)


class ChatItemBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    price: float
    condition: ItemCondition
    image_urls: list[str]
    status: ItemStatus
    location: str | None = None


class ChatMessageCreateRequest(BaseModel):
    content: str = Field(default="", max_length=1000)
    image_urls: list[str] = Field(default_factory=list)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        return clean_message_content(value)

    @field_validator("image_urls")
    @classmethod
    def clean_images(cls, value: list[str]) -> list[str]:
        return validate_message_image_urls(value)

    @model_validator(mode="after")
    def require_content_or_image(self) -> "ChatMessageCreateRequest":
        if not self.content and not self.image_urls:
            raise ValueError("消息内容和图片不能同时为空")
        return self


class ChatMessageImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: UserBrief
    content: str
    image_urls: list[str] = Field(default_factory=list)
    created_at: datetime


class ChatThreadOut(BaseModel):
    id: int
    item: ChatItemBrief
    buyer: UserBrief
    seller: UserBrief
    counterpart: UserBrief
    last_message: ChatMessageOut | None = None
    unread_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChatThreadDetailOut(ChatThreadOut):
    messages: list[ChatMessageOut] = Field(default_factory=list)


class ChatMarkReadOut(BaseModel):
    thread_id: int
    unread_count: int = 0
