"""建表与初始化分类数据。"""

from __future__ import annotations

import logging

from sqlalchemy import func, select

from campus_market_backend.db.base import Base
from campus_market_backend.db.session import SessionLocal, engine
from campus_market_backend.models import (  # noqa: F401
    Category,
    ChatMessage,
    ChatMessageImage,
    ChatThread,
    ChatThreadRead,
    Conversation,
    ConversationRead,
    CreditAccount,
    CreditLog,
    Demand,
    Item,
    KnowledgeDocument,
    Message,
    MessageImage,
    OperationLog,
    Order,
    Report,
    Review,
    RiskReview,
    User,
)

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES: list[dict[str, object]] = [
    {"name": "数码电子", "description": "手机、电脑、耳机与配件", "sort_order": 1},
    {"name": "图书教材", "description": "教材、考试资料与课外书", "sort_order": 2},
    {"name": "生活用品", "description": "宿舍小家电、收纳与日用品", "sort_order": 3},
    {"name": "服饰鞋包", "description": "衣物、鞋子与箱包", "sort_order": 4},
    {"name": "运动户外", "description": "健身、球类与户外装备", "sort_order": 5},
    {"name": "学习办公", "description": "文具、桌具与办公设备", "sort_order": 6},
    {"name": "美妆个护", "description": "护肤、美妆与个人护理", "sort_order": 7},
    {"name": "其他闲置", "description": "未归入以上分类的闲置物品", "sort_order": 8},
]


def init_db() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        category_count = db.scalar(select(func.count(Category.id)))
        if category_count == 0:
            db.add_all([Category(**category) for category in DEFAULT_CATEGORIES])
            db.commit()
            logger.info("已初始化 %d 个默认商品分类", len(DEFAULT_CATEGORIES))
