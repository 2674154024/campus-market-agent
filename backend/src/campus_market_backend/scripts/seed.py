"""初始化数据库、分类，并按需创建管理员账号。

示例：
    python -m campus_market_backend.scripts.seed --admin-username admin \
        --admin-email admin@campus.edu --admin-password 'ChangeMe123'
"""

from __future__ import annotations

import argparse

from sqlalchemy import func, or_, select

from campus_market_backend.core.security import hash_password
from campus_market_backend.db.init_db import init_db
from campus_market_backend.db.session import SessionLocal
from campus_market_backend.models import User
from campus_market_backend.schemas.user import UserRole


def create_admin(
    username: str,
    email: str,
    password: str,
    nickname: str | None = None,
) -> bool:
    with SessionLocal() as db:
        existing = db.scalar(
            select(User).where(
                or_(
                    func.lower(User.username) == username.lower(),
                    func.lower(User.email) == email.lower(),
                )
            )
        )
        if existing is not None:
            print(f"用户已存在（{existing.username} / {existing.email}），未做修改。")
            return False

        admin = User(
            username=username.strip(),
            email=email.strip().lower(),
            password_hash=hash_password(password),
            nickname=nickname or username.strip(),
            role=UserRole.admin.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"已创建管理员：{admin.username} <{admin.email}>")
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化校园二手交易系统数据库")
    parser.add_argument("--admin-username", help="管理员用户名")
    parser.add_argument("--admin-email", help="管理员邮箱；不填时默认为 <用户名>@campus.edu.cn")
    parser.add_argument("--admin-password", help="管理员密码（至少 8 位）")
    parser.add_argument("--admin-nickname", help="管理员昵称")
    args = parser.parse_args()

    init_db()

    if args.admin_username or args.admin_password:
        if not args.admin_username or not args.admin_password:
            parser.error("创建管理员时必须同时提供 --admin-username 和 --admin-password")
        if len(args.admin_password) < 8:
            parser.error("管理员密码至少 8 位")
        email = args.admin_email or f"{args.admin_username}@campus.edu.cn"
        create_admin(
            username=args.admin_username,
            email=email,
            password=args.admin_password,
            nickname=args.admin_nickname,
        )
    else:
        print("数据库与默认分类已初始化；未创建管理员账号。")


if __name__ == "__main__":
    main()
