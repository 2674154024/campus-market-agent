from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from campus_market_backend.schemas.common import Pagination
from campus_market_backend.schemas.item import ItemCondition, ItemStatus
from campus_market_backend.schemas.review import ReviewOut
from campus_market_backend.schemas.user import UserBrief
from campus_market_backend.schemas.validators import (
    clean_message_content,
    clean_optional_text,
    validate_message_image_urls,
)


class OrderStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    completed = "completed"
    canceled = "canceled"
    rejected = "rejected"


class OrderRole(str, Enum):
    buyer = "buyer"
    seller = "seller"


class OrderAction(str, Enum):
    accept = "accept"
    reject = "reject"
    complete = "complete"
    cancel = "cancel"


class OrderItemBrief(BaseModel):
    id: int
    title: str
    price: float
    condition: ItemCondition
    image_urls: list[str]
    status: ItemStatus
    location: str | None = None


class OrderDemandBrief(BaseModel):
    id: int
    title: str
    status: str
    budget_min: float | None = None
    budget_max: float | None = None


class OrderOut(BaseModel):
    id: int
    order_no: str
    status: OrderStatus
    quantity: int
    unit_price: float
    total_amount: float
    trade_location: str | None = None
    remark: str | None = None
    cancel_reason: str | None = None
    item: OrderItemBrief
    demand: OrderDemandBrief | None = None
    buyer: UserBrief
    seller: UserBrief
    conversation_id: int | None = None
    created_at: datetime
    updated_at: datetime
    accepted_at: datetime | None = None
    completed_at: datetime | None = None
    canceled_at: datetime | None = None


class OrderCreate(BaseModel):
    item_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)
    demand_id: int | None = Field(default=None, gt=0)
    trade_location: str | None = Field(default=None, max_length=100)
    remark: str | None = Field(default=None, max_length=500)

    @field_validator("trade_location", "remark")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class OrderActionRequest(BaseModel):
    action: OrderAction
    reason: str | None = Field(default=None, max_length=200)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class MessageCreateRequest(BaseModel):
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
    def require_content_or_image(self) -> "MessageCreateRequest":
        if not self.content and not self.image_urls:
            raise ValueError("消息内容和图片不能同时为空")
        return self


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: UserBrief
    content: str
    image_urls: list[str] = Field(default_factory=list)
    created_at: datetime


class OrderDetailOut(OrderOut):
    messages: list[MessageOut] = Field(default_factory=list)
    reviews: list[ReviewOut] = Field(default_factory=list)
    allowed_actions: list[OrderAction] = Field(default_factory=list)
    reviewed_by_me: bool = False


class OrderPage(BaseModel):
    items: list[OrderOut]
    pagination: Pagination


class OrderMarkReadOut(BaseModel):
    order_id: int
    unread_count: int = 0
