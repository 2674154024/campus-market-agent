from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.notification import NotificationSummary
from campus_market_backend.services import chat_service, order_service

router = APIRouter()


@router.get("/summary", response_model=ApiResponse[NotificationSummary])
def get_summary(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[NotificationSummary]:
    chat_threads = chat_service.list_unread_notifications(db, actor)
    order_conversations = order_service.list_unread_notifications(db, actor)
    return ApiResponse(
        data=NotificationSummary(
            chat_unread_total=sum(item.unread_count for item in chat_threads),
            order_unread_total=sum(
                item.unread_count for item in order_conversations
            ),
            chat_threads=chat_threads,
            order_conversations=order_conversations,
        )
    )
