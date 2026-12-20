from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.core.security import decode_access_token
from campus_market_backend.db.session import SessionLocal
from campus_market_backend.models import User
from campus_market_backend.schemas.user import UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(401, "AUTH_TOKEN_INVALID", "登录凭证无效，请重新登录") from exc

    user = db.get(User, user_id)
    if user is None:
        raise AppError(401, "AUTH_USER_NOT_FOUND", "用户不存在")
    if not user.is_active:
        raise AppError(401, "AUTH_ACCOUNT_DISABLED", "账号已被停用，请联系管理员")
    return user


def get_current_user(
    user: User | None = Depends(get_optional_user),
) -> User:
    if user is None:
        raise AppError(401, "AUTH_NOT_AUTHENTICATED", "请先登录")
    return user


def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role != UserRole.admin.value:
        raise AppError(403, "AUTH_FORBIDDEN", "需要管理员权限")
    return current_user
