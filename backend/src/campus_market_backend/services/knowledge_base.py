"""校园交易知识库：Markdown 切块、向量索引与混合检索。

知识源为 ``backend/knowledge`` 下的 Markdown 文件，按二级标题切成段落块。
向量复用 M4 的 embedding_service 和 vector_store；当向量相似度不足或存储降级时，
用中文二元组关键词重合度补充排序，保证没有 BGE / ChromaDB 时也能演示 RAG。
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from campus_market_backend.core.config import settings
from campus_market_backend.models import KnowledgeDocument
from campus_market_backend.services import embedding_service, vector_store

logger = logging.getLogger(__name__)

_MAX_CHUNK_CHARS = 520
_MIN_CHUNK_CHARS = 30

_LOCK = threading.RLock()
_CHUNKS: list["KnowledgeChunk"] | None = None
_SIGNATURE = ""
_EMBEDDING_PROVIDER = ""
_VECTOR_ENGINE = ""

_STOPWORDS = {
    "怎么",
    "如何",
    "可以",
    "需要",
    "什么",
    "是否",
    "这个",
    "那个",
    "一下",
    "如果",
    "我们",
    "对方",
    "交易",
    "校园",
    "问题",
    "哪些",
    "有没有",
}


@dataclass(frozen=True)
class KnowledgeChunk:
    id: int
    document: str
    section: str
    content: str

    @property
    def embedding_text(self) -> str:
        return f"{self.document} {self.section}\n{self.content}"

    @property
    def excerpt(self) -> str:
        text = " ".join(self.content.split())
        if len(text) <= 180:
            return text
        return text[:177] + "..."


@dataclass(frozen=True)
class KnowledgeMatch:
    chunk: KnowledgeChunk
    score: float


@dataclass(frozen=True)
class KnowledgeSearchResult:
    matches: list[KnowledgeMatch]
    provider: str
    engine: str
    total_chunks: int


def reset_knowledge_index() -> None:
    """清空知识库缓存（供测试和知识文件变更后的显式刷新使用）。"""
    global _CHUNKS, _SIGNATURE, _EMBEDDING_PROVIDER, _VECTOR_ENGINE
    with _LOCK:
        _CHUNKS = None
        _SIGNATURE = ""
        _EMBEDDING_PROVIDER = ""
        _VECTOR_ENGINE = ""


def _tokenize(text: str) -> set[str]:
    normalized = (text or "").lower()
    tokens = set(re.findall(r"[a-z0-9]{2,}", normalized))
    cjk = "".join(re.findall(r"[\u4e00-\u9fff]", normalized))
    tokens.update(cjk[index : index + 2] for index in range(len(cjk) - 1))
    tokens.difference_update(_STOPWORDS)
    return tokens


def _keyword_score(query_tokens: set[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    chunk_tokens = _tokenize(text)
    return len(query_tokens & chunk_tokens) / len(query_tokens)


def _split_long_text(text: str) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        pieces = [paragraph]
        if len(paragraph) > _MAX_CHUNK_CHARS:
            pieces = [
                piece.strip()
                for piece in re.split(r"(?<=[。！？；])", paragraph)
                if piece.strip()
            ]
        for piece in pieces:
            if not current:
                current = piece
            elif len(current) + len(piece) + 2 <= _MAX_CHUNK_CHARS:
                current = f"{current}\n{piece}"
            else:
                chunks.append(current)
                current = piece
        if len(current) >= _MAX_CHUNK_CHARS:
            chunks.append(current)
            current = ""
    if current.strip():
        chunks.append(current)

    final: list[str] = []
    for chunk in chunks:
        if len(chunk) <= _MAX_CHUNK_CHARS * 2:
            final.append(chunk)
            continue
        for index in range(0, len(chunk), _MAX_CHUNK_CHARS):
            final.append(chunk[index : index + _MAX_CHUNK_CHARS])
    return [chunk for chunk in final if len(chunk) >= _MIN_CHUNK_CHARS]


def _parse_document(path: Path) -> tuple[str, list[tuple[str, str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = path.stem
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip() or title
            break

    sections: list[tuple[str, str]] = []
    current_section = "概述"
    current_lines: list[str] = []
    for line in lines:
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if current_lines:
                sections.append((current_section, "\n".join(current_lines).strip()))
            current_section = line[3:].strip() or "概述"
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines:
        sections.append((current_section, "\n".join(current_lines).strip()))
    return title, [(section, body) for section, body in sections if body]


def _load_chunks_from_disk() -> list[KnowledgeChunk]:
    knowledge_dir = settings.knowledge_path
    if not knowledge_dir.is_dir():
        logger.warning("知识库目录不存在: %s", knowledge_dir)
        return []

    chunks: list[KnowledgeChunk] = []
    for path in sorted(knowledge_dir.glob("*.md")):
        try:
            title, sections = _parse_document(path)
        except OSError as exc:
            logger.warning("知识库文件读取失败 %s: %s", path, exc)
            continue
        for section, body in sections:
            for text in _split_long_text(body):
                chunks.append(
                    KnowledgeChunk(
                        id=len(chunks) + 1,
                        document=title,
                        section=section,
                        content=text,
                    )
                )
    return chunks


def _file_signature() -> str:
    knowledge_dir = settings.knowledge_path
    if not knowledge_dir.is_dir():
        return "missing"
    entries: list[str] = []
    for path in sorted(knowledge_dir.glob("*.md")):
        try:
            stat = path.stat()
            entries.append(f"{path.name}:{stat.st_mtime_ns}:{stat.st_size}")
        except OSError:
            continue
    return "|".join(entries) or "empty"


def _load_chunks_from_database(db: Session, start_id: int) -> list[KnowledgeChunk]:
    docs = db.scalars(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.status == "published")
        .order_by(KnowledgeDocument.id)
    ).all()
    chunks: list[KnowledgeChunk] = []
    for doc in docs:
        title = (doc.title or "知识文档").strip() or "知识文档"
        category = (doc.category or "交易规则").strip() or "交易规则"
        sections: list[tuple[str, str]] = []
        current_section = category
        current_lines: list[str] = []
        for line in (doc.content or "").splitlines():
            if line.startswith("# "):
                continue
            if line.startswith("## "):
                if current_lines:
                    sections.append((current_section, "\n".join(current_lines).strip()))
                current_section = line[3:].strip() or category
                current_lines = []
            else:
                current_lines.append(line)
        if current_lines:
            sections.append((current_section, "\n".join(current_lines).strip()))
        if not sections:
            sections = [(category, (doc.content or "").strip())]
        for section, body in sections:
            if not body.strip():
                continue
            texts = _split_long_text(body)
            if not texts:
                # _split_long_text 会过滤掉极短片段，至少保留非空 section。
                texts = [body.strip()]
            for text in texts:
                chunks.append(
                    KnowledgeChunk(
                        id=start_id + len(chunks),
                        document=title,
                        section=section,
                        content=text,
                    )
                )
    return chunks


def _database_signature(db: Session | None) -> str:
    if db is None:
        return "db:none"
    docs = db.scalars(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.status == "published")
        .order_by(KnowledgeDocument.id)
    ).all()
    if not docs:
        return "db:empty"
    parts = [
        f"{doc.id}:{doc.updated_at.isoformat() if doc.updated_at else ''}:"
        f"{hashlib.sha1((doc.content or '').encode('utf-8')).hexdigest()}"
        for doc in docs
    ]
    return "db:" + "|".join(parts)


def _ensure_index(force: bool = False, db: Session | None = None) -> list[KnowledgeChunk]:
    global _CHUNKS, _SIGNATURE, _EMBEDDING_PROVIDER, _VECTOR_ENGINE
    signature = f"{_file_signature()}|{_database_signature(db)}"
    if not force and _CHUNKS is not None and signature == _SIGNATURE:
        return _CHUNKS

    chunks = _load_chunks_from_disk()
    if db is not None:
        chunks.extend(_load_chunks_from_database(db, start_id=len(chunks)))
    if chunks:
        embeddings, provider = embedding_service.embed_texts(
            [chunk.embedding_text for chunk in chunks]
        )
        engine = vector_store.sync_vectors(
            "knowledge",
            [chunk.id for chunk in chunks],
            [chunk.embedding_text for chunk in chunks],
            embeddings,
        )
    else:
        provider = embedding_service.resolve_provider()
        engine = vector_store.active_engine()

    with _LOCK:
        _CHUNKS = chunks
        _SIGNATURE = signature
        _EMBEDDING_PROVIDER = provider
        _VECTOR_ENGINE = engine
    return chunks


def count_chunks(db: Session | None = None) -> int:
    return len(_ensure_index(db=db))


def index_info(db: Session | None = None) -> dict[str, str | int]:
    chunks = _ensure_index(db=db)
    return {
        "provider": _EMBEDDING_PROVIDER,
        "engine": _VECTOR_ENGINE,
        "chunks": len(chunks),
    }


def search_knowledge(
    query: str,
    top_k: int = 4,
    *,
    db: Session | None = None,
) -> KnowledgeSearchResult:
    """混合检索知识库，返回按综合相关度排序的片段。"""
    query_text = (query or "").strip()
    if not query_text:
        return KnowledgeSearchResult([], _EMBEDDING_PROVIDER, _VECTOR_ENGINE, 0)

    with _LOCK:
        chunks = _ensure_index(db=db)
        provider = _EMBEDDING_PROVIDER
        engine = _VECTOR_ENGINE
        query_embeddings, query_provider = embedding_service.embed_texts([query_text])
        query_embedding = query_embeddings[0]
        if query_provider != provider:
            chunks = _ensure_index(force=True, db=db)
            provider = _EMBEDDING_PROVIDER
            engine = _VECTOR_ENGINE
            query_embeddings, _ = embedding_service.embed_texts([query_text])
            query_embedding = query_embeddings[0]

        if not chunks:
            return KnowledgeSearchResult([], provider, engine, 0)

        vector_scores = dict(
            vector_store.query_vectors(
                "knowledge",
                query_embedding,
                [chunk.id for chunk in chunks],
                max(top_k * 3, top_k),
            )[0]
        )
        engine = vector_store.active_engine()

    query_tokens = _tokenize(query_text)
    matches: list[KnowledgeMatch] = []
    for chunk in chunks:
        vector_score = float(vector_scores.get(chunk.id, 0.0))
        keyword_score = _keyword_score(query_tokens, chunk.embedding_text)
        score = 0.75 * vector_score + 0.25 * keyword_score
        if score <= 0.02:
            continue
        matches.append(KnowledgeMatch(chunk=chunk, score=round(score, 6)))

    matches.sort(key=lambda item: (-item.score, item.chunk.id))
    return KnowledgeSearchResult(matches[:top_k], provider, engine, len(chunks))
