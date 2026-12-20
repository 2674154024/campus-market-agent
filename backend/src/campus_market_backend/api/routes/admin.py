from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from campus_market_backend.api.deps import get_db, require_admin
from campus_market_backend.models import User
from campus_market_backend.schemas.admin import (
    AdminDemandStatusUpdate,
    AdminItemStatusUpdate,
    CategoryCreate,
    CategoryUpdate,
    OperationLogPage,
)
from campus_market_backend.schemas.assistant import (
    RiskReviewAction,
    RiskReviewOut,
    RiskReviewPage,
    RiskReviewStatus,
)
from campus_market_backend.schemas.common import ApiResponse, MessageData
from campus_market_backend.schemas.demand import DemandOut, DemandPage, DemandStatus
from campus_market_backend.schemas.item import (
    CategoryOut,
    ItemOut,
    ItemPage,
    ItemStatus,
)
from campus_market_backend.schemas.knowledge_doc import (
    KnowledgeDocCreate,
    KnowledgeDocOut,
    KnowledgeDocPage,
    KnowledgeDocStatus,
    KnowledgeDocUpdate,
)
from campus_market_backend.schemas.report import (
    ReportOut,
    ReportPage,
    ReportStatus,
    ReportUpdateRequest,
)
from campus_market_backend.schemas.user import (
    UserOut,
    UserPage,
    UserRole,
    UserStatusUpdate,
)
from campus_market_backend.services import (
    admin_service,
    knowledge_doc_service,
    report_service,
    risk_service,
    user_service,
)

router = APIRouter()


@router.get("/users", response_model=ApiResponse[UserPage])
def list_users(
    keyword: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    role: UserRole | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[UserPage]:
    page_data = user_service.list_users(
        db,
        keyword=keyword,
        is_active=is_active,
        role=role,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(data=page_data)


@router.patch("/users/{user_id}/status", response_model=ApiResponse[UserOut])
def update_user_status(
    payload: UserStatusUpdate,
    user_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[UserOut]:
    user = user_service.set_user_status(db, admin_user, user_id, payload.is_active)
    return ApiResponse(data=UserOut.model_validate(user))


@router.get("/risk-reviews", response_model=ApiResponse[RiskReviewPage])
def list_risk_reviews(
    status: RiskReviewStatus | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[RiskReviewPage]:
    return ApiResponse(
        data=risk_service.list_risk_reviews(
            db,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@router.patch("/risk-reviews/{review_id}", response_model=ApiResponse[RiskReviewOut])
def review_risk_review(
    payload: RiskReviewAction,
    review_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[RiskReviewOut]:
    return ApiResponse(
        data=risk_service.review_risk_review(
            db,
            review_id,
            admin_user,
            payload,
        )
    )


@router.post("/categories", response_model=ApiResponse[CategoryOut], status_code=201)
def create_category(
    payload: CategoryCreate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[CategoryOut]:
    return ApiResponse(data=admin_service.create_category(db, admin_user, payload))


@router.patch("/categories/{category_id}", response_model=ApiResponse[CategoryOut])
def update_category(
    payload: CategoryUpdate,
    category_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[CategoryOut]:
    return ApiResponse(
        data=admin_service.update_category(db, admin_user, category_id, payload)
    )


@router.delete("/categories/{category_id}", response_model=ApiResponse[MessageData])
def delete_category(
    category_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[MessageData]:
    admin_service.delete_category(db, admin_user, category_id)
    return ApiResponse(data=MessageData(message="分类已删除"))


@router.get("/items", response_model=ApiResponse[ItemPage])
def list_admin_items(
    keyword: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    status: ItemStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemPage]:
    return ApiResponse(
        data=admin_service.list_admin_items(
            db,
            keyword=keyword,
            category_id=category_id,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@router.patch("/items/{item_id}/status", response_model=ApiResponse[ItemOut])
def update_admin_item_status(
    payload: AdminItemStatusUpdate,
    item_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[ItemOut]:
    return ApiResponse(
        data=admin_service.set_item_status(db, admin_user, item_id, payload)
    )


@router.get("/demands", response_model=ApiResponse[DemandPage])
def list_admin_demands(
    keyword: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    status: DemandStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandPage]:
    return ApiResponse(
        data=admin_service.list_admin_demands(
            db,
            keyword=keyword,
            category_id=category_id,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@router.patch("/demands/{demand_id}/status", response_model=ApiResponse[DemandOut])
def update_admin_demand_status(
    payload: AdminDemandStatusUpdate,
    demand_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[DemandOut]:
    return ApiResponse(
        data=admin_service.set_demand_status(db, admin_user, demand_id, payload)
    )


@router.get("/reports", response_model=ApiResponse[ReportPage])
def list_reports(
    status: ReportStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[ReportPage]:
    return ApiResponse(
        data=report_service.list_reports(
            db,
            status=status,
            page=page,
            page_size=page_size,
        )
    )


@router.patch("/reports/{report_id}", response_model=ApiResponse[ReportOut])
def review_report(
    payload: ReportUpdateRequest,
    report_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[ReportOut]:
    return ApiResponse(
        data=report_service.review_report(db, report_id, admin_user, payload)
    )


@router.get("/knowledge-docs", response_model=ApiResponse[KnowledgeDocPage])
def list_knowledge_docs(
    status: KnowledgeDocStatus | None = Query(default=None),
    category: str | None = Query(default=None, max_length=50),
    keyword: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[KnowledgeDocPage]:
    return ApiResponse(
        data=knowledge_doc_service.list_docs(
            db,
            status=status,
            category=category,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/knowledge-docs/{doc_id}", response_model=ApiResponse[KnowledgeDocOut])
def get_knowledge_doc(
    doc_id: int = Path(ge=1),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[KnowledgeDocOut]:
    return ApiResponse(data=knowledge_doc_service.get_doc(db, doc_id))


@router.post(
    "/knowledge-docs",
    response_model=ApiResponse[KnowledgeDocOut],
    status_code=201,
)
def create_knowledge_doc(
    payload: KnowledgeDocCreate,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[KnowledgeDocOut]:
    return ApiResponse(
        data=knowledge_doc_service.create_doc(db, admin_user, payload)
    )


@router.patch("/knowledge-docs/{doc_id}", response_model=ApiResponse[KnowledgeDocOut])
def update_knowledge_doc(
    payload: KnowledgeDocUpdate,
    doc_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[KnowledgeDocOut]:
    return ApiResponse(
        data=knowledge_doc_service.update_doc(db, admin_user, doc_id, payload)
    )


@router.delete("/knowledge-docs/{doc_id}", response_model=ApiResponse[MessageData])
def delete_knowledge_doc(
    doc_id: int = Path(ge=1),
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[MessageData]:
    knowledge_doc_service.delete_doc(db, admin_user, doc_id)
    return ApiResponse(data=MessageData(message="知识文档已删除"))


@router.get("/logs", response_model=ApiResponse[OperationLogPage])
def list_operation_logs(
    action: str | None = Query(default=None, max_length=100),
    keyword: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiResponse[OperationLogPage]:
    return ApiResponse(
        data=admin_service.list_logs(
            db,
            action=action,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    )
