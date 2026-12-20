from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.credit import CreditDetail
from campus_market_backend.services import credit_service

router = APIRouter()


@router.get("/me", response_model=ApiResponse[CreditDetail])
def get_my_credit(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[CreditDetail]:
    return ApiResponse(data=credit_service.get_credit_detail(db, actor.id))


@router.get("/{user_id}", response_model=ApiResponse[CreditDetail])
def get_user_credit(
    user_id: int = Path(ge=1),
    db: Session = Depends(get_db),
) -> ApiResponse[CreditDetail]:
    return ApiResponse(data=credit_service.get_credit_detail(db, user_id))
