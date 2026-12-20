from decimal import Decimal

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import (
    get_current_user,
    get_db,
    get_optional_user,
)
from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.item import (
    ItemCondition,
    ItemCreate,
    ItemOut,
    ItemPage,
    ItemParseRequest,
    ItemParseResult,
    ItemSort,
    ItemStatus,
    ItemUpdate,
)
from campus_market_backend.services import item_parser, item_service

router = APIRouter()


@router.get("", response_model=ApiResponse[ItemPage])
def list_items(
    keyword: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    condition: ItemCondition | None = None,
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    location: str | None = Query(default=None, max_length=100),
    sort: ItemSort = ItemSort.latest,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemPage]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise AppError(400, "VALIDATION_ERROR", "最低价不能高于最高价")

    page_data = item_service.list_public_items(
        db,
        keyword=keyword,
        category_id=category_id,
        condition=condition,
        min_price=min_price,
        max_price=max_price,
        location=location,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=page_data)


@router.get("/mine", response_model=ApiResponse[ItemPage])
def list_my_items(
    status: ItemStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemPage]:
    page_data = item_service.list_owner_items(
        db,
        seller_id=current_user.id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=page_data)


@router.post("/parse", response_model=ApiResponse[ItemParseResult])
def parse_item(
    payload: ItemParseRequest,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemParseResult]:
    return ApiResponse(data=item_parser.parse_item_text(db, payload.text))


@router.get("/{item_id}", response_model=ApiResponse[ItemOut])
def get_item(
    item_id: int = Path(ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemOut]:
    return ApiResponse(data=item_service.get_item_for_view(db, item_id, current_user))


@router.post("", status_code=201, response_model=ApiResponse[ItemOut])
def create_item(
    payload: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemOut]:
    return ApiResponse(data=item_service.create_item(db, current_user, payload))


@router.patch("/{item_id}", response_model=ApiResponse[ItemOut])
def update_item(
    payload: ItemUpdate,
    item_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemOut]:
    return ApiResponse(
        data=item_service.update_item(db, item_id, current_user, payload)
    )
