"""创建用于多智能体联动演示的卖家、买家账号与示例供需数据。

示例：
    python -m campus_market_backend.scripts.demo_data
"""

from __future__ import annotations

import argparse
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from campus_market_backend.core.security import hash_password
from campus_market_backend.db.init_db import init_db
from campus_market_backend.db.session import SessionLocal
from campus_market_backend.models import Category, Demand, Item, User
from campus_market_backend.schemas.user import UserRole


def _get_or_create_user(
    db: Session,
    *,
    username: str,
    nickname: str,
    password: str,
    phone: str,
    student_id: str,
    campus: str,
) -> tuple[User, bool]:
    existing = db.scalar(
        select(User).where(
            or_(
                func.lower(User.username) == username.lower(),
                func.lower(User.email) == f"{username.lower()}@campus.edu.cn",
            )
        )
    )
    if existing is not None:
        print(f"演示用户已存在：{existing.username} <{existing.email}>")
        return existing, False

    user = User(
        username=username,
        email=f"{username.lower()}@campus.edu.cn",
        password_hash=hash_password(password),
        nickname=nickname,
        phone=phone,
        student_id=student_id,
        campus=campus,
        role=UserRole.student.value,
        is_active=True,
    )
    db.add(user)
    db.flush()
    print(f"已创建演示用户：{user.username} <{user.email}>")
    return user, True


def _category_id(db: Session, name: str) -> int | None:
    category = db.scalar(select(Category).where(Category.name == name))
    return category.id if category else None


def _add_item_if_missing(
    db: Session,
    *,
    seller: User,
    category_id: int,
    title: str,
    description: str,
    price: Decimal,
    original_price: Decimal | None,
    condition: str,
    quantity: int,
    brand: str | None,
    specification: str | None,
    location: str | None,
    available_time: str | None,
    tags: list[str],
) -> bool:
    existing = db.scalar(
        select(Item).where(Item.seller_id == seller.id, Item.title == title)
    )
    if existing is not None:
        print(f"示例商品已存在：{existing.title} (#{existing.id})")
        return False

    db.add(
        Item(
            seller_id=seller.id,
            category_id=category_id,
            title=title,
            description=description,
            price=price,
            original_price=original_price,
            condition=condition,
            quantity=quantity,
            brand=brand,
            specification=specification,
            location=location,
            available_time=available_time,
            tags=tags,
            image_urls=[],
            status="active",
        )
    )
    db.flush()
    print(f"已创建示例商品：{title}")
    return True


def _add_demand_if_missing(
    db: Session,
    *,
    buyer: User,
    category_id: int,
    title: str,
    description: str,
    preferred_brand: str | None,
    specification: str | None,
    condition: str | None,
    budget_min: Decimal | None,
    budget_max: Decimal | None,
    quantity: int,
    location: str | None,
    acceptable_time: str | None,
    tags: list[str],
) -> bool:
    existing = db.scalar(
        select(Demand).where(Demand.buyer_id == buyer.id, Demand.title == title)
    )
    if existing is not None:
        print(f"示例求购已存在：{existing.title} (#{existing.id})")
        return False

    db.add(
        Demand(
            buyer_id=buyer.id,
            category_id=category_id,
            title=title,
            description=description,
            preferred_brand=preferred_brand,
            specification=specification,
            condition=condition,
            budget_min=budget_min,
            budget_max=budget_max,
            quantity=quantity,
            location=location,
            acceptable_time=acceptable_time,
            tags=tags,
            status="open",
            parse_source="manual",
            parse_meta=None,
        )
    )
    db.flush()
    print(f"已创建示例求购：{title}")
    return True


def create_demo_data(password: str = "Demo123456") -> None:
    init_db()
    with SessionLocal() as db:
        seller, _ = _get_or_create_user(
            db,
            username="demo_seller",
            nickname="演示卖家",
            password=password,
            phone="13800000001",
            student_id="20230001",
            campus="东校区",
        )
        buyer, _ = _get_or_create_user(
            db,
            username="demo_buyer",
            nickname="演示买家",
            password=password,
            phone="13800000002",
            student_id="20230002",
            campus="东校区",
        )

        digital = _category_id(db, "数码电子")
        books = _category_id(db, "图书教材")
        outdoor = _category_id(db, "运动户外")
        if digital is None or books is None or outdoor is None:
            raise RuntimeError("默认分类缺失，请先执行 init_db")

        _add_item_if_missing(
            db,
            seller=seller,
            category_id=digital,
            title="红米 K90 手机 12+256",
            description=(
                "自用红米 K90 手机，九成新，功能正常，无拆修，带原装充电器和保护壳。"
                "支持东区图书馆当面验货，支持手机功能检查。"
            ),
            price=Decimal("1200.00"),
            original_price=Decimal("1999.00"),
            condition="good",
            quantity=1,
            brand="红米",
            specification="12G+256G",
            location="东区图书馆",
            available_time="工作日晚间",
            tags=["手机", "红米", "数码"],
        )
        _add_item_if_missing(
            db,
            seller=seller,
            category_id=digital,
            title="九成新机械键盘 87 键",
            description="87 键机械键盘，青轴，宿舍使用半年，按键正常，支持东区图书馆当面验货。",
            price=Decimal("180.00"),
            original_price=Decimal("299.00"),
            condition="good",
            quantity=1,
            brand="京造",
            specification="87 键 青轴",
            location="东区图书馆",
            available_time="周末下午",
            tags=["键盘", "机械键盘", "外设"],
        )
        _add_item_if_missing(
            db,
            seller=seller,
            category_id=books,
            title="高等数学教材（第七版）",
            description="高等数学教材，有少量笔记，适合新学期使用，西区教学楼面交。",
            price=Decimal("25.00"),
            original_price=Decimal("49.00"),
            condition="good",
            quantity=2,
            brand=None,
            specification="第七版 上册",
            location="西区教学楼",
            available_time="工作日中午",
            tags=["教材", "高数", "学习"],
        )

        _add_demand_if_missing(
            db,
            buyer=buyer,
            category_id=digital,
            title="求购红米 K90 手机",
            description="想收一台红米 K90 手机，九成新左右，预算 1000 - 3000 元，东区面交。",
            preferred_brand="红米",
            specification="12G+256G",
            condition="good",
            budget_min=Decimal("1000.00"),
            budget_max=Decimal("3000.00"),
            quantity=1,
            location="东区图书馆",
            acceptable_time="周末下午",
            tags=["手机", "红米"],
        )
        _add_demand_if_missing(
            db,
            buyer=buyer,
            category_id=digital,
            title="求购一把机械键盘",
            description="求购机械键盘，青轴或红轴都可以，预算 100 - 300 元，宿舍使用。",
            preferred_brand=None,
            specification="87 键",
            condition="like_new",
            budget_min=Decimal("100.00"),
            budget_max=Decimal("300.00"),
            quantity=1,
            location="东区宿舍",
            acceptable_time="工作日晚间",
            tags=["键盘", "机械键盘"],
        )
        _add_demand_if_missing(
            db,
            buyer=buyer,
            category_id=outdoor,
            title="求购二手自行车",
            description="求购一辆二手自行车用于校园代步，预算 100 - 500 元，周末可面交。",
            preferred_brand=None,
            specification=None,
            condition="good",
            budget_min=Decimal("100.00"),
            budget_max=Decimal("500.00"),
            quantity=1,
            location="东区宿舍楼下",
            acceptable_time="周末",
            tags=["自行车", "代步"],
        )

        db.commit()

    print("联调演示数据已就绪。")
    print("演示卖家：demo_seller / 演示买家：demo_buyer / 密码：Demo123456")


def main() -> None:
    parser = argparse.ArgumentParser(description="创建联调演示账号与示例供需数据")
    parser.add_argument(
        "--password",
        default="Demo123456",
        help="演示账号密码（至少 8 位，默认 Demo123456）",
    )
    args = parser.parse_args()
    if len(args.password) < 8:
        parser.error("演示账号密码至少 8 位")
    create_demo_data(args.password)


if __name__ == "__main__":
    main()
