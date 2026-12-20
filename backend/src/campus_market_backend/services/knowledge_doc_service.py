"""管理员维护的校园交易知识文档 CRUD。"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import KnowledgeDocument, User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.knowledge_doc import (
    KnowledgeDocCreate,
    KnowledgeDocOut,
    KnowledgeDocPage,
    KnowledgeDocStatus,
    KnowledgeDocUpdate,
)
from campus_market_backend.services import operation_log
from campus_market_backend.services.common import like_pattern
from campus_market_backend.schemas.validators import clean_required_text


def _get_doc(db: Session, doc_id: int) -> KnowledgeDocument | None:
    return db.scalar(
        select(KnowledgeDocument)
        .options()
        .execution_options(populate_existing=True)
        .where(KnowledgeDocument.id == doc_id)
    )


def get_doc(db: Session, doc_id: int) -> KnowledgeDocOut:
    doc = _get_doc(db, doc_id)
    if doc is None:
        raise AppError(404, "KNOWLEDGE_DOC_NOT_FOUND", "知识文档不存在")
    return KnowledgeDocOut.model_validate(doc)


def list_docs(
    db: Session,
    *,
    status: KnowledgeDocStatus | None,
    category: str | None,
    keyword: str | None,
    page: int,
    page_size: int,
) -> KnowledgeDocPage:
    conditions = []
    if status is not None:
        conditions.append(KnowledgeDocument.status == status.value)
    if category:
        conditions.append(KnowledgeDocument.category == category.strip())
    if keyword and keyword.strip():
        pattern = like_pattern(keyword.strip())
        conditions.append(
            or_(
                KnowledgeDocument.title.ilike(pattern),
                KnowledgeDocument.content.ilike(pattern),
                KnowledgeDocument.category.ilike(pattern),
            )
        )
    total = (
        db.scalar(select(func.count()).select_from(KnowledgeDocument).where(*conditions))
        or 0
    )
    docs = db.scalars(
        select(KnowledgeDocument)
        .where(*conditions)
        .order_by(KnowledgeDocument.updated_at.desc(), KnowledgeDocument.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return KnowledgeDocPage(
        items=[KnowledgeDocOut.model_validate(doc) for doc in docs],
        pagination=build_pagination(total, page, page_size),
    )


def create_doc(
    db: Session,
    admin: User,
    payload: KnowledgeDocCreate,
) -> KnowledgeDocOut:
    doc = KnowledgeDocument(
        title=payload.title,
        category=payload.category,
        content=payload.content,
        status=payload.status.value,
        author_id=admin.id,
    )
    db.add(doc)
    db.flush()
    operation_log.record(
        db,
        actor_id=admin.id,
        action="knowledge.create",
        target_type="knowledge_doc",
        target_id=doc.id,
        summary=f"新增知识文档《{doc.title}》",
    )
    db.commit()
    created = _get_doc(db, doc.id)
    if created is None:
        raise AppError(500, "KNOWLEDGE_DOC_CREATE_FAILED", "知识文档创建失败")
    return KnowledgeDocOut.model_validate(created)


def update_doc(
    db: Session,
    admin: User,
    doc_id: int,
    payload: KnowledgeDocUpdate,
) -> KnowledgeDocOut:
    doc = _get_doc(db, doc_id)
    if doc is None:
        raise AppError(404, "KNOWLEDGE_DOC_NOT_FOUND", "知识文档不存在")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key == "status" and value is not None:
            setattr(doc, key, value.value)
        else:
            setattr(doc, key, value)
    operation_log.record(
        db,
        actor_id=admin.id,
        action="knowledge.update",
        target_type="knowledge_doc",
        target_id=doc.id,
        summary=f"更新知识文档《{doc.title}》",
    )
    db.commit()
    updated = _get_doc(db, doc_id)
    if updated is None:
        raise AppError(500, "KNOWLEDGE_DOC_UPDATE_FAILED", "知识文档更新失败")
    return KnowledgeDocOut.model_validate(updated)


def delete_doc(db: Session, admin: User, doc_id: int) -> None:
    doc = _get_doc(db, doc_id)
    if doc is None:
        raise AppError(404, "KNOWLEDGE_DOC_NOT_FOUND", "知识文档不存在")
    title = doc.title
    operation_log.record(
        db,
        actor_id=admin.id,
        action="knowledge.delete",
        target_type="knowledge_doc",
        target_id=doc.id,
        summary=f"删除知识文档《{title}》",
    )
    db.delete(doc)
    db.commit()
