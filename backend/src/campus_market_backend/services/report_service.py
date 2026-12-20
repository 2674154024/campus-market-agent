"""举报提交、我的举报与管理员审核。"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.db.base import utcnow
from campus_market_backend.models import Demand, Item, Order, Report, User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.report import (
    ReportAction,
    ReportCreate,
    ReportOut,
    ReportPage,
    ReportStatus,
    ReportUpdateRequest,
)
from campus_market_backend.services import credit_service, operation_log


def _get_report(db: Session, report_id: int) -> Report | None:
    return db.scalar(
        select(Report)
        .options()
        .execution_options(populate_existing=True)
        .where(Report.id == report_id)
    )


def _resolve_target(
    db: Session,
    target_type: str,
    target_id: int,
    reporter: User,
) -> int:
    if target_type == "item":
        item = db.get(Item, target_id)
        if item is None:
            raise AppError(404, "REPORT_TARGET_NOT_FOUND", "举报的商品不存在")
        target_user_id = item.seller_id
    elif target_type == "demand":
        demand = db.get(Demand, target_id)
        if demand is None:
            raise AppError(404, "REPORT_TARGET_NOT_FOUND", "举报的求购需求不存在")
        target_user_id = demand.buyer_id
    elif target_type == "user":
        target = db.get(User, target_id)
        if target is None:
            raise AppError(404, "REPORT_TARGET_NOT_FOUND", "举报的用户不存在")
        target_user_id = target.id
    elif target_type == "order":
        order = db.get(Order, target_id)
        if order is None:
            raise AppError(404, "REPORT_TARGET_NOT_FOUND", "举报的订单不存在")
        if reporter.id not in (order.buyer_id, order.seller_id):
            raise AppError(403, "REPORT_FORBIDDEN", "只能举报自己参与的订单")
        target_user_id = (
            order.seller_id if reporter.id == order.buyer_id else order.buyer_id
        )
    else:
        raise AppError(400, "REPORT_TARGET_INVALID", "不支持的举报对象")
    if target_user_id == reporter.id:
        raise AppError(400, "REPORT_SELF", "不能举报自己")
    return target_user_id


def create_report(db: Session, reporter: User, payload: ReportCreate) -> ReportOut:
    target_user_id = _resolve_target(
        db, payload.target_type.value, payload.target_id, reporter
    )
    duplicate = db.scalar(
        select(Report.id).where(
            Report.reporter_id == reporter.id,
            Report.target_type == payload.target_type.value,
            Report.target_id == payload.target_id,
            Report.status == ReportStatus.pending.value,
        )
    )
    if duplicate is not None:
        raise AppError(409, "REPORT_DUPLICATE", "你已对该对象提交待处理举报")
    report = Report(
        reporter_id=reporter.id,
        target_type=payload.target_type.value,
        target_id=payload.target_id,
        target_user_id=target_user_id,
        reason=payload.reason,
        description=payload.description,
        evidence_urls=payload.evidence_urls,
        status=ReportStatus.pending.value,
    )
    db.add(report)
    db.flush()
    operation_log.record(
        db,
        actor_id=reporter.id,
        action="report.create",
        target_type="report",
        target_id=report.id,
        summary=f"举报 {payload.target_type.value} #{payload.target_id}：{payload.reason}",
    )
    db.commit()
    created = _get_report(db, report.id)
    if created is None:
        raise AppError(500, "REPORT_CREATE_FAILED", "举报提交失败")
    return ReportOut.model_validate(created)


def list_my_reports(
    db: Session,
    reporter: User,
    *,
    page: int,
    page_size: int,
) -> ReportPage:
    condition = Report.reporter_id == reporter.id
    total = db.scalar(select(func.count()).select_from(Report).where(condition)) or 0
    reports = db.scalars(
        select(Report)
        .options()
        .where(condition)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ReportPage(
        items=[ReportOut.model_validate(report) for report in reports],
        pagination=build_pagination(total, page, page_size),
    )


def list_reports(
    db: Session,
    *,
    status: ReportStatus | None,
    page: int,
    page_size: int,
) -> ReportPage:
    condition = []
    if status is not None:
        condition.append(Report.status == status.value)
    total = db.scalar(select(func.count()).select_from(Report).where(*condition)) or 0
    reports = db.scalars(
        select(Report)
        .options()
        .where(*condition)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ReportPage(
        items=[ReportOut.model_validate(report) for report in reports],
        pagination=build_pagination(total, page, page_size),
    )


def review_report(
    db: Session,
    report_id: int,
    admin: User,
    payload: ReportUpdateRequest,
) -> ReportOut:
    report = _get_report(db, report_id)
    if report is None:
        raise AppError(404, "REPORT_NOT_FOUND", "举报记录不存在")
    if report.status != ReportStatus.pending.value:
        raise AppError(409, "REPORT_ALREADY_HANDLED", "该举报已处理")
    report.status = (
        ReportStatus.upheld.value
        if payload.action == ReportAction.uphold
        else ReportStatus.rejected.value
    )
    report.admin_note = payload.admin_note
    report.handled_by_id = admin.id
    report.handled_at = utcnow()
    if payload.action == ReportAction.uphold:
        if report.target_type == "item":
            item = db.get(Item, report.target_id)
            if item is not None:
                item.status = "offline"
        elif report.target_type == "demand":
            demand = db.get(Demand, report.target_id)
            if demand is not None:
                demand.status = "closed"
        credit_service.record_report_upheld(db, report)
    operation_log.record(
        db,
        actor_id=admin.id,
        action=f"report.{report.status}",
        target_type="report",
        target_id=report.id,
        summary=f"管理员处理举报 #{report.id}：{report.status}",
    )
    db.commit()
    updated = _get_report(db, report.id)
    if updated is None:
        raise AppError(500, "REPORT_UPDATE_FAILED", "举报处理失败")
    return ReportOut.model_validate(updated)
