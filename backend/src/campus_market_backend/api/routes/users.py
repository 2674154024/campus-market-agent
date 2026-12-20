from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse, MessageData
from campus_market_backend.schemas.user import PasswordChange, UserOut, UserUpdate
from campus_market_backend.services import user_service

router = APIRouter()


@router.get("/me", response_model=ApiResponse[UserOut])
def get_profile(current_user: User = Depends(get_current_user)) -> ApiResponse[UserOut]:
    return ApiResponse(data=UserOut.model_validate(current_user))


@router.patch("/me", response_model=ApiResponse[UserOut])
def update_profile(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[UserOut]:
    user = user_service.update_profile(db, current_user, payload)
    return ApiResponse(data=UserOut.model_validate(user))


@router.post("/me/password", response_model=ApiResponse[MessageData])
def change_password(
    payload: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[MessageData]:
    user_service.change_password(db, current_user, payload)
    return ApiResponse(data=MessageData(message="密码已更新"))
