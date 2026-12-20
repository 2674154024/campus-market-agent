from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_db
from campus_market_backend.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.services import auth_service

router = APIRouter()


@router.post("/register", status_code=201, response_model=ApiResponse[TokenResponse])
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    user = auth_service.register_user(db, payload)
    return ApiResponse(data=auth_service.build_token_response(user))


@router.post("/login", response_model=ApiResponse[TokenResponse])
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    user = auth_service.authenticate_user(db, payload.username, payload.password)
    return ApiResponse(data=auth_service.build_token_response(user))
