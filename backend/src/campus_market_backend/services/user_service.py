from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from campus_market_backend.core.exceptions import AppError
from campus_market_backend.core.security import hash_password, verify_password
from campus_market_backend.models import User
from campus_market_backend.schemas.common import build_pagination
from campus_market_backend.schemas.user import (
    PasswordChange,
    UserOut,
    UserPage,
    UserRole,
    UserUpdate,
)
from campus_market_backend.services.common import like_pattern


def update_profile(db: Session, user: User, payload: UserUpdate) -> User:
    updates = payload.model_dump(exclude_unset=True)

    if "email" in updates:
        if updates["email"] is None:
            raise AppError(422, "VALIDATION_ERROR", "邮箱不能为空")
        email = str(updates["email"]).lower()
        existing = db.scalar(
            select(User.id).where(func.lower(User.email) == email, User.id != user.id)
        )
        if existing:
            raise AppError(409, "USER_EMAIL_TAKEN", "邮箱已被其他账号使用")
        updates["email"] = email

    if "nickname" in updates and updates["nickname"] is None:
        raise AppError(422, "VALIDATION_ERROR", "昵称不能为空")

    for key, value in updates.items():
        setattr(user, key, value)

    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, payload: PasswordChange) -> None:
    if not verify_password(payload.old_password, user.password_hash):
        raise AppError(400, "USER_PASSWORD_INCORRECT", "原密码不正确")
    user.password_hash = hash_password(payload.new_password)
    db.commit()


def list_users(
    db: Session,
    *,
    keyword: str | None,
    is_active: bool | None,
    role: UserRole | None,
    page: int,
    page_size: int,
) -> UserPage:
    filters = []
    if keyword and keyword.strip():
        pattern = like_pattern(keyword.strip())
        filters.append(
            or_(
                User.username.ilike(pattern, escape="\\"),
                User.nickname.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
            )
        )
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))
    if role is not None:
        filters.append(User.role == role.value)

    total = db.scalar(select(func.count(User.id)).where(*filters)) or 0
    users = db.scalars(
        select(User)
        .where(*filters)
        .order_by(User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return UserPage(
        users=[UserOut.model_validate(user) for user in users],
        pagination=build_pagination(total=total, page=page, page_size=page_size),
    )


def set_user_status(db: Session, admin_user: User, user_id: int, is_active: bool) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "用户不存在")
    if user.id == admin_user.id and not is_active:
        raise AppError(400, "ADMIN_CANNOT_DISABLE_SELF", "不能停用当前登录的管理员账号")

    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user
