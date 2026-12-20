"""用户信用账户与信用分变动。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.db.base import utcnow
from campus_market_backend.models import (
    CreditAccount,
    CreditLog,
    Order,
    Report,
    Review,
    User,
)
from campus_market_backend.schemas.credit import (
    CreditDetail,
    CreditLogOut,
    CreditSummary,
)
from campus_market_backend.schemas.user import UserBrief

_DEFAULT_SCORE = 100
_MAX_SCORE = 120
_LOG_LIMIT = 100
_LEVELS = ((90, "信用优秀"), (75, "信用良好"), (60, "信用一般"))


def level_for_score(score: int) -> str:
    for threshold, label in _LEVELS:
        if score >= threshold:
            return label
    return "信用较低"


def _account_for(db: Session, user_id: int) -> CreditAccount | None:
    return db.scalar(
        select(CreditAccount)
        .options(joinedload(CreditAccount.user))
        .where(CreditAccount.user_id == user_id)
    )


def ensure_account(db: Session, user_id: int) -> CreditAccount:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "用户不存在")
    account = _account_for(db, user_id)
    if account is None:
        account = CreditAccount(user_id=user_id, user=user, score=_DEFAULT_SCORE)
        db.add(account)
        db.flush()
    return account


def _average_rating(account: CreditAccount) -> float | None:
    if account.reviews_received <= 0:
        return None
    return round(account.rating_sum / account.reviews_received, 2)


def _summary(account: CreditAccount) -> CreditSummary:
    return CreditSummary(
        user=UserBrief.model_validate(account.user),
        score=account.score,
        level=level_for_score(account.score),
        completed_orders=account.completed_orders,
        canceled_orders=account.canceled_orders,
        reports_upheld=account.reports_upheld,
        reviews_received=account.reviews_received,
        average_rating=_average_rating(account),
        updated_at=account.updated_at,
    )


def _default_summary(user: User) -> CreditSummary:
    return CreditSummary(
        user=UserBrief.model_validate(user),
        score=_DEFAULT_SCORE,
        level=level_for_score(_DEFAULT_SCORE),
        completed_orders=0,
        canceled_orders=0,
        reports_upheld=0,
        reviews_received=0,
        average_rating=None,
        updated_at=None,
    )


def apply_change(
    db: Session,
    user_id: int,
    *,
    delta: int,
    reason: str,
    category: str,
    related_type: str | None = None,
    related_id: int | None = None,
) -> CreditAccount:
    account = ensure_account(db, user_id)
    new_score = max(0, min(_MAX_SCORE, account.score + delta))
    actual_delta = new_score - account.score
    account.score = new_score
    account.updated_at = utcnow()
    db.add(
        CreditLog(
            account_id=account.id,
            user_id=user_id,
            delta=actual_delta,
            reason=reason,
            category=category,
            related_type=related_type,
            related_id=related_id,
            score_after=new_score,
        )
    )
    return account


def record_order_completed(db: Session, order: Order) -> None:
    for user_id in (order.buyer_id, order.seller_id):
        account = ensure_account(db, user_id)
        account.completed_orders += 1
        apply_change(
            db,
            user_id,
            delta=2,
            reason=f"订单 {order.order_no} 已完成",
            category="order_completed",
            related_type="order",
            related_id=order.id,
        )


def record_order_canceled(db: Session, order: Order, reason: str) -> None:
    for user_id in (order.buyer_id, order.seller_id):
        account = ensure_account(db, user_id)
        account.canceled_orders += 1
        apply_change(
            db,
            user_id,
            delta=0,
            reason=reason,
            category="order_canceled",
            related_type="order",
            related_id=order.id,
        )


def record_review(db: Session, review: Review) -> None:
    account = ensure_account(db, review.reviewee_id)
    account.reviews_received += 1
    account.rating_sum += review.rating
    delta = (review.rating - 3) * 2
    apply_change(
        db,
        review.reviewee_id,
        delta=delta,
        reason=f"订单 {review.order_id} 收到 {review.rating} 星评价",
        category="review",
        related_type="review",
        related_id=review.id,
    )


def record_report_upheld(db: Session, report: Report) -> None:
    account = ensure_account(db, report.target_user_id)
    account.reports_upheld += 1
    apply_change(
        db,
        report.target_user_id,
        delta=-10,
        reason=f"举报成立：{report.reason}",
        category="report_upheld",
        related_type="report",
        related_id=report.id,
    )


def _logs(db: Session, user_id: int) -> list[CreditLogOut]:
    logs = db.scalars(
        select(CreditLog)
        .where(CreditLog.user_id == user_id)
        .order_by(CreditLog.created_at.desc(), CreditLog.id.desc())
        .limit(_LOG_LIMIT)
    ).all()
    return [CreditLogOut.model_validate(log) for log in logs]


def get_credit_detail(db: Session, user_id: int) -> CreditDetail:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "用户不存在")
    account = _account_for(db, user_id)
    if account is None:
        summary = _default_summary(user)
        return CreditDetail(**summary.model_dump(), logs=[])
    summary = _summary(account)
    return CreditDetail(**summary.model_dump(), logs=_logs(db, user_id))


def get_credit_summary(db: Session, user_id: int) -> CreditSummary:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "用户不存在")
    account = _account_for(db, user_id)
    if account is None:
        return _default_summary(user)
    return _summary(account)
