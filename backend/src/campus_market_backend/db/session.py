"""数据库引擎与会话。"""

import json

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from campus_market_backend.core.config import PROJECT_ROOT, settings


def _json_serializer(value: object) -> str:
    """JSON 列保留中文字面内容，便于关键词检索。"""
    return json.dumps(value, ensure_ascii=False)


if settings.database_url.startswith("sqlite"):
    (PROJECT_ROOT / "data").mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
        json_serializer=_json_serializer,
        future=True,
    )
else:
    engine = create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=3600,
        json_serializer=_json_serializer,
        future=True,
    )

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)
