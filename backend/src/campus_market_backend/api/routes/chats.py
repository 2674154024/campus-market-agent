from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.chat import (
    ChatMarkReadOut,
    ChatMessageCreateRequest,
    ChatMessageOut,
    ChatThreadCreate,
    ChatThreadDetailOut,
    ChatThreadOut,
)
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.services import chat_service

router = APIRouter()


@router.get("/threads", response_model=ApiResponse[list[ChatThreadOut]])
def list_threads(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[list[ChatThreadOut]]:
    return ApiResponse(data=chat_service.list_threads(db, actor))


@router.post("/threads", response_model=ApiResponse[ChatThreadDetailOut])
def start_thread(
    payload: ChatThreadCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ChatThreadDetailOut]:
    return ApiResponse(data=chat_service.start_thread(db, actor, payload))


@router.get("/threads/{thread_id}", response_model=ApiResponse[ChatThreadDetailOut])
def get_thread(
    thread_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ChatThreadDetailOut]:
    return ApiResponse(data=chat_service.get_thread_detail(db, thread_id, actor))


@router.post(
    "/threads/{thread_id}/messages",
    response_model=ApiResponse[ChatMessageOut],
    status_code=201,
)
def send_message(
    payload: ChatMessageCreateRequest,
    thread_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ChatMessageOut]:
    return ApiResponse(
        data=chat_service.send_message(db, thread_id, actor, payload)
    )


@router.post(
    "/threads/{thread_id}/read",
    response_model=ApiResponse[ChatMarkReadOut],
)
def mark_read(
    thread_id: int = Path(ge=1),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ChatMarkReadOut]:
    return ApiResponse(data=chat_service.mark_thread_read(db, thread_id, actor))
