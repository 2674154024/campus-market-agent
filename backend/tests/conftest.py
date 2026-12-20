from __future__ import annotations

import json
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from campus_market_backend.api.deps import get_db
from campus_market_backend.core.config import settings
from campus_market_backend.core.security import hash_password
from campus_market_backend.db.base import Base
from campus_market_backend.main import app
from campus_market_backend.models import Category, User
from campus_market_backend.services import (
    embedding_service,
    knowledge_base,
    vector_store,
)

DEFAULT_CATEGORIES = [
    "数码电子",
    "图书教材",
    "生活用品",
    "服饰鞋包",
    "运动户外",
    "学习办公",
    "美妆个护",
    "其他闲置",
]


@pytest.fixture(scope="session", autouse=True)
def fast_password_hashing() -> Generator[None, None, None]:
    original_rounds = settings.bcrypt_rounds
    settings.bcrypt_rounds = 4
    yield
    settings.bcrypt_rounds = original_rounds


@pytest.fixture()
def session_factory() -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        json_serializer=lambda value: json.dumps(value, ensure_ascii=False),
        future=True,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    with testing_session() as db:
        for index, name in enumerate(DEFAULT_CATEGORIES, start=1):
            db.add(Category(name=name, description=f"{name}分类", sort_order=index))
        db.commit()

    yield testing_session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def isolate_match_runtime(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """M4/M5 测试默认使用确定性哈希向量、内存向量库和无密钥云端，避免联网。"""
    monkeypatch.setattr(settings, "llm_provider", "deepseek")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "embedding_provider", "hash")
    monkeypatch.setattr(settings, "vector_store_backend", "memory")
    embedding_service.reset_embedding_cache()
    vector_store.reset_vector_store()
    knowledge_base.reset_knowledge_index()
    yield
    embedding_service.reset_embedding_cache()
    vector_store.reset_vector_store()
    knowledge_base.reset_knowledge_index()


@pytest.fixture()
def client(session_factory: sessionmaker[Session]) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    test_client.close()
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_factory(client: TestClient, session_factory: sessionmaker[Session]):
    counter = {"value": 0}

    def create_admin() -> dict[str, str]:
        counter["value"] += 1
        username = f"admin{counter['value']}"
        email = f"{username}@example.com"
        password = "AdminPass123!"
        with session_factory() as db:
            db.add(
                User(
                    username=username,
                    email=email,
                    password_hash=hash_password(password),
                    nickname=username,
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()
        response = client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}

    return create_admin
