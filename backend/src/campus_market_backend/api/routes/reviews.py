from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.review import ReviewCreate, ReviewOut, ReviewPage
from campus_market_backend.services import review_service

router = APIRouter()


@router.post("/orders/{order_id}", response_model=ApiResponse[ReviewOut], status_code=201)
def create_review(
    payload: ReviewCreate,
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ReviewOut]:
    return ApiResponse(
        data=review_service.create_review(db, order_id, actor, payload)
    )


@router.get("/users/{user_id}", response_model=ApiResponse[ReviewPage])
def list_user_reviews(
    user_id: int = Path(ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> ApiResponse[ReviewPage]:
    return ApiResponse(
        data=review_service.list_reviews_for_user(
            db,
            user_id,
            page=page,
            page_size=page_size,
        )
    )
