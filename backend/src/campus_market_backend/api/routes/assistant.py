from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_current_user, get_db
from campus_market_backend.models import User
from campus_market_backend.schemas.assistant import (
    AssistantStatus,
    BriefRequest,
    BriefResult,
    CommunicationRequest,
    CommunicationResult,
    GuideResult,
    PriceRequest,
    PriceResult,
    QARequest,
    QAResult,
    RiskReviewRequest,
    RiskReviewResult,
    ViewerRole,
)
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.services import (
    assistant_service,
    communication_service,
    pricing_service,
    qa_service,
    risk_service,
)

router = APIRouter()


@router.get("/status", response_model=ApiResponse[AssistantStatus])
def get_status(
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[AssistantStatus]:
    return ApiResponse(data=assistant_service.get_assistant_status(db))


@router.get("/guide", response_model=ApiResponse[GuideResult])
def get_guide(
    role: ViewerRole = Query(default=ViewerRole.buyer),
    _actor: User = Depends(get_current_user),
) -> ApiResponse[GuideResult]:
    return ApiResponse(data=assistant_service.build_guide(role))


@router.post("/price", response_model=ApiResponse[PriceResult])
def assess_price(
    payload: PriceRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[PriceResult]:
    return ApiResponse(data=pricing_service.evaluate_price(db, actor, payload))


@router.post("/communication", response_model=ApiResponse[CommunicationResult])
def build_communication(
    payload: CommunicationRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[CommunicationResult]:
    return ApiResponse(
        data=communication_service.generate_communication(db, actor, payload)
    )


@router.post("/risk", response_model=ApiResponse[RiskReviewResult])
def assess_transaction_risk(
    payload: RiskReviewRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[RiskReviewResult]:
    return ApiResponse(data=risk_service.assess_risk(db, actor, payload))


@router.post("/qa", response_model=ApiResponse[QAResult])
def answer_qa(
    payload: QARequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[QAResult]:
    return ApiResponse(data=qa_service.answer_question(db, actor, payload))


@router.post("/brief", response_model=ApiResponse[BriefResult])
def build_brief(
    payload: BriefRequest,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse[BriefResult]:
    return ApiResponse(data=assistant_service.build_brief(db, actor, payload))
