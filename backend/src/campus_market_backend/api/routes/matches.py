from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.match import DemandMatchResult, ItemMatchResult
from campus_market_backend.services import matching_service

router = APIRouter()


@router.get("/demands/{demand_id}", response_model=ApiResponse[DemandMatchResult])
def match_for_demand(
    demand_id: int = Path(ge=1),
    limit: int = Query(default=10, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandMatchResult]:
    """需求找商品。"""
    return ApiResponse(data=matching_service.match_demand(db, demand_id, current_user, limit=limit))


@router.get("/items/{item_id}", response_model=ApiResponse[ItemMatchResult])
def match_for_item(
    item_id: int = Path(ge=1),
    limit: int = Query(default=10, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemMatchResult]:
    """商品找需求。"""
    return ApiResponse(data=matching_service.match_item(db, item_id, current_user, limit=limit))
