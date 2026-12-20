from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.core.security import create_access_token, hash_password, verify_password
from campus_market_backend.models import User
from campus_market_backend.schemas.auth import RegisterRequest, TokenResponse
from campus_market_backend.schemas.user import UserOut, UserRole


def register_user(db: Session, payload: RegisterRequest) -> User:
    username = payload.username.strip()
    email = str(payload.email).lower()

    username_exists = db.scalar(
        select(User.id).where(func.lower(User.username) == username.lower())
    )
    if username_exists:
        raise AppError(409, "USER_USERNAME_TAKEN", "用户名已被注册")

    email_exists = db.scalar(select(User.id).where(func.lower(User.email) == email))
    if email_exists:
        raise AppError(409, "USER_EMAIL_TAKEN", "邮箱已被注册")

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(payload.password),
        nickname=payload.nickname or username,
        role=UserRole.student.value,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "USER_DUPLICATE", "用户名或邮箱已被注册") from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, identifier: str, password: str) -> User:
    normalized = identifier.strip().lower()
    user = db.scalar(
        select(User).where(
            or_(
                func.lower(User.username) == normalized,
                func.lower(User.email) == normalized,
            )
        )
    )
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "AUTH_INVALID_CREDENTIALS", "用户名或密码错误")
    if not user.is_active:
        raise AppError(403, "AUTH_ACCOUNT_DISABLED", "账号已被停用，请联系管理员")
    return user


def build_token_response(user: User) -> TokenResponse:
    token, expires_in = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )
