from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.report import ReportCreate, ReportOut, ReportPage
from campus_market_backend.services import report_service

router = APIRouter()


@router.post("", response_model=ApiResponse[ReportOut], status_code=201)
def create_report(
    payload: ReportCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ReportOut]:
    return ApiResponse(data=report_service.create_report(db, actor, payload))


@router.get("/mine", response_model=ApiResponse[ReportPage])
def list_my_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[ReportPage]:
    return ApiResponse(
        data=report_service.list_my_reports(
            db,
            actor,
            page=page,
            page_size=page_size,
        )
    )
