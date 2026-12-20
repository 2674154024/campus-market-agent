"""关键操作日志记录工具。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from campus_market_backend.models import OperationLog


def record(
    db: Session,
    *,
    actor_id: int | None,
    action: str,
    summary: str,
    target_type: str | None = None,
    target_id: int | None = None,
    detail: dict[str, Any] | None = None,
) -> OperationLog:
    """在当前事务中加入一条操作日志，由调用方统一提交。"""
    entry = OperationLog(
        actor_id=actor_id,
        action=action[:50],
        target_type=target_type,
        target_id=target_id,
        summary=summary[:255],
        detail=detail,
    )
    db.add(entry)
    return entry
