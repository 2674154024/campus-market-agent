from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.order import (
    MessageCreateRequest,
    MessageOut,
    OrderActionRequest,
    OrderCreate,
    OrderDetailOut,
    OrderMarkReadOut,
    OrderPage,
    OrderRole,
    OrderStatus,
)
from campus_market_backend.services import order_service

router = APIRouter()


@router.get("", response_model=ApiResponse[OrderPage])
def list_my_orders(
    role: OrderRole | None = Query(default=None),
    status: OrderStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderPage]:
    return ApiResponse(
        data=order_service.list_orders(
            db,
            actor,
            role=role,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@router.post("", response_model=ApiResponse[OrderDetailOut], status_code=201)
def create_order(
    payload: OrderCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderDetailOut]:
    return ApiResponse(data=order_service.create_order(db, actor, payload))


@router.get("/{order_id}", response_model=ApiResponse[OrderDetailOut])
def get_order(
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderDetailOut]:
    return ApiResponse(data=order_service.get_order_detail(db, order_id, actor))


@router.post("/{order_id}/actions", response_model=ApiResponse[OrderDetailOut])
def perform_order_action(
    payload: OrderActionRequest,
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderDetailOut]:
    return ApiResponse(
        data=order_service.perform_order_action(db, order_id, actor, payload)
    )


@router.get("/{order_id}/messages", response_model=ApiResponse[list[MessageOut]])
def list_messages(
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[list[MessageOut]]:
    return ApiResponse(data=order_service.list_messages(db, order_id, actor))


@router.post(
    "/{order_id}/messages",
    response_model=ApiResponse[MessageOut],
    status_code=201,
)
def send_message(
    payload: MessageCreateRequest,
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[MessageOut]:
    return ApiResponse(data=order_service.send_message(db, order_id, actor, payload))


@router.post(
    "/{order_id}/messages/read",
    response_model=ApiResponse[OrderMarkReadOut],
)
def mark_messages_read(
    order_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[OrderMarkReadOut]:
    return ApiResponse(data=order_service.mark_order_read(db, order_id, actor))
