"""订单完成后的买卖双方互评。"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import Order, Review, User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.review import ReviewCreate, ReviewOut, ReviewPage
from campus_market_backend.services import credit_service, operation_log


def _get_review(db: Session, review_id: int) -> Review | None:
    return db.scalar(
        select(Review)
        .options()
        .execution_options(populate_existing=True)
        .where(Review.id == review_id)
    )


def create_review(
    db: Session,
    order_id: int,
    reviewer: User,
    payload: ReviewCreate,
) -> ReviewOut:
    order = db.get(Order, order_id)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "订单不存在")
    if reviewer.id not in (order.buyer_id, order.seller_id):
        raise AppError(403, "REVIEW_FORBIDDEN", "只有订单双方可以评价")
    if order.status != "completed":
        raise AppError(409, "REVIEW_ORDER_NOT_COMPLETED", "只有已完成的订单可以评价")
    duplicate = db.scalar(
        select(Review.id).where(
            Review.order_id == order.id,
            Review.reviewer_id == reviewer.id,
        )
    )
    if duplicate is not None:
        raise AppError(409, "REVIEW_ALREADY_EXISTS", "你已评价过该订单")
    reviewee_id = order.seller_id if reviewer.id == order.buyer_id else order.buyer_id
    review = Review(
        order_id=order.id,
        reviewer_id=reviewer.id,
        reviewee_id=reviewee_id,
        rating=payload.rating,
        content=payload.content,
    )
    db.add(review)
    db.flush()
    credit_service.record_review(db, review)
    operation_log.record(
        db,
        actor_id=reviewer.id,
        action="review.create",
        target_type="review",
        target_id=review.id,
        summary=f"评价订单 {order.order_no}：{payload.rating} 星",
    )
    db.commit()
    created = db.scalar(
        select(Review)
        .options()
        .execution_options(populate_existing=True)
        .where(Review.id == review.id)
    )
    if created is None:
        raise AppError(500, "REVIEW_CREATE_FAILED", "评价创建失败")
    return ReviewOut.model_validate(created)


def list_reviews_for_user(
    db: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
) -> ReviewPage:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "用户不存在")
    total = (
        db.scalar(
            select(func.count()).select_from(Review).where(Review.reviewee_id == user_id)
        )
        or 0
    )
    average = db.scalar(
        select(func.avg(Review.rating)).where(Review.reviewee_id == user_id)
    )
    reviews = db.scalars(
        select(Review)
        .options()
        .where(Review.reviewee_id == user_id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ReviewPage(
        items=[ReviewOut.model_validate(review) for review in reviews],
        pagination=build_pagination(total, page, page_size),
        average_rating=round(float(average), 2) if average is not None else None,
    )
