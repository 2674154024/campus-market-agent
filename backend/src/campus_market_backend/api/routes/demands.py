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
from campus_market_backend.schemas.demand import (
    DemandCreate,
    DemandOut,
    DemandPage,
    DemandParseRequest,
    DemandParseResult,
    DemandSort,
    DemandStatus,
    DemandUpdate,
)
from campus_market_backend.schemas.item import ItemCondition
from campus_market_backend.services import demand_parser, demand_service

router = APIRouter()


@router.post("/parse", response_model=ApiResponse[DemandParseResult])
def parse_demand(
    payload: DemandParseRequest,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandParseResult]:
    result = demand_parser.parse_demand_text(db, payload.text)
    return ApiResponse(data=result)


@router.get("", response_model=ApiResponse[DemandPage])
def list_demands(
    keyword: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    condition: ItemCondition | None = None,
    min_budget: Decimal | None = Query(default=None, ge=0),
    max_budget: Decimal | None = Query(default=None, ge=0),
    location: str | None = Query(default=None, max_length=100),
    sort: DemandSort = DemandSort.latest,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandPage]:
    if min_budget is not None and max_budget is not None and min_budget > max_budget:
        raise AppError(400, "VALIDATION_ERROR", "最低预算不能高于最高预算")

    page_data = demand_service.list_public_demands(
        db,
        keyword=keyword,
        category_id=category_id,
        condition=condition,
        min_budget=min_budget,
        max_budget=max_budget,
        location=location,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=page_data)


@router.get("/mine", response_model=ApiResponse[DemandPage])
def list_my_demands(
    status: DemandStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandPage]:
    page_data = demand_service.list_owner_demands(
        db,
        buyer_id=current_user.id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=page_data)


@router.get("/{demand_id}", response_model=ApiResponse[DemandOut])
def get_demand(
    demand_id: int = Path(ge=1),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandOut]:
    return ApiResponse(
        data=demand_service.get_demand_for_view(db, demand_id, current_user)
    )


@router.post("", status_code=201, response_model=ApiResponse[DemandOut])
def create_demand(
    payload: DemandCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandOut]:
    return ApiResponse(data=demand_service.create_demand(db, current_user, payload))


@router.patch("/{demand_id}", response_model=ApiResponse[DemandOut])
def update_demand(
    payload: DemandUpdate,
    demand_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandOut]:
    return ApiResponse(
        data=demand_service.update_demand(db, demand_id, current_user, payload)
    )
