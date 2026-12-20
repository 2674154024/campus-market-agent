from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    model_config = ConfigDict()

    success: bool = True
    data: T


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


class Pagination(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class MessageData(BaseModel):
    message: str


def build_pagination(total: int, page: int, page_size: int) -> Pagination:
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    return Pagination(page=page, page_size=page_size, total=total, total_pages=total_pages)
