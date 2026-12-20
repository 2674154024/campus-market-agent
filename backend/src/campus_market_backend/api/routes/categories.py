from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_db
from campus_market_backend.models import Category
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.item import CategoryOut

router = APIRouter()


@router.get("", response_model=ApiResponse[list[CategoryOut]])
def list_categories(db: Session = Depends(get_db)) -> ApiResponse[list[CategoryOut]]:
    categories = db.scalars(select(Category).order_by(Category.sort_order.asc(), Category.id.asc())).all()
    return ApiResponse(data=[CategoryOut.model_validate(category) for category in categories])
