"""向量检索存储。

优先使用 ChromaDB 持久化集合（按向量维度区分集合，避免切换模型时维度冲突）；
ChromaDB 未安装、不可用或显式配置为 memory 时，使用进程内的余弦向量检索。
"""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Sequence

from campus_market_backend.core.config import settings

logger = logging.getLogger(__name__)

_CLIENT: object | None = None
_CLIENT_PATH: str | None = None
_CHROMA_IMPORT_FAILED = False
_LOCK = threading.RLock()
_MEMORY: dict[str, dict[int, list[float]]] = {}


def reset_vector_store() -> None:
    """清空客户端与内存向量（主要供测试使用）。"""
    global _CLIENT, _CLIENT_PATH, _CHROMA_IMPORT_FAILED
    with _LOCK:
        _CLIENT = None
        _CLIENT_PATH = None
        _CHROMA_IMPORT_FAILED = False
        _MEMORY.clear()


def _backend() -> str:
    value = (settings.vector_store_backend or "auto").strip().lower()
    if value not in {"auto", "chroma", "memory"}:
        logger.warning("未知 VECTOR_STORE_BACKEND=%s，按 auto 处理", value)
        return "auto"
    return value


def _get_client() -> object | None:
    global _CLIENT, _CLIENT_PATH, _CHROMA_IMPORT_FAILED
    if _backend() == "memory":
        return None
    if _CHROMA_IMPORT_FAILED:
        return None

    try:
        import chromadb
        from chromadb.config import Settings as ChromaSettings
    except ImportError:
        logger.warning("未安装 ChromaDB，将使用内存向量检索")
        _CHROMA_IMPORT_FAILED = True
        return None

    path = settings.vector_db_path
    try:
        path.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            if _CLIENT is not None and _CLIENT_PATH == str(path):
                return _CLIENT
            _CLIENT = chromadb.PersistentClient(
                path=str(path),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            _CLIENT_PATH = str(path)
            return _CLIENT
    except Exception as exc:  # noqa: BLE001 - 文件权限、引擎初始化失败都走内存降级
        logger.warning("ChromaDB 初始化失败，将使用内存向量检索: %s", exc)
        _CHROMA_IMPORT_FAILED = True
        return None


def _collection(kind: str, dimension: int) -> object | None:
    client = _get_client()
    if client is None:
        return None
    try:
        return client.get_or_create_collection(  # type: ignore[attr-defined]
            name=f"campus_{kind}_dim{dimension}",
            metadata={"hnsw:space": "cosine"},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("ChromaDB 集合不可用，将使用内存向量检索: %s", exc)
        return None


def active_engine() -> str:
    """返回当前实际可用的向量检索引擎：chroma 或 memory。"""
    return "chroma" if _get_client() is not None else "memory"


def _normalize(values: Sequence[float]) -> list[float]:
    vector = [float(value) for value in values]
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    denominator = math.sqrt(sum(value * value for value in left)) * math.sqrt(
        sum(value * value for value in right)
    )
    if denominator == 0.0:
        return 0.0
    return max(0.0, min(1.0, sum(a * b for a, b in zip(left, right)) / denominator))


def sync_vectors(
    kind: str,
    ids: Sequence[int],
    texts: Sequence[str],
    embeddings: Sequence[Sequence[float]],
    metadatas: Sequence[dict] | None = None,
) -> str:
    """写入/更新候选向量，返回本次实际使用的检索引擎。"""
    records = [int(record_id) for record_id in ids]
    if not records:
        return active_engine()

    memory = _MEMORY.setdefault(kind, {})
    for record_id, embedding in zip(records, embeddings):
        memory[record_id] = _normalize(embedding)

    collection = _collection(kind, len(embeddings[0])) if embeddings else None
    if collection is None:
        return "memory"

    try:
        collection.upsert(  # type: ignore[attr-defined]
            ids=[str(record_id) for record_id in records],
            documents=[str(text) for text in texts],
            embeddings=[[float(value) for value in embedding] for embedding in embeddings],
            metadatas=list(metadatas) if metadatas is not None else None,
        )
        return "chroma"
    except Exception as exc:  # noqa: BLE001 - 写入失败时仍可使用内存向量
        logger.warning("ChromaDB 向量写入失败，将使用内存向量检索: %s", exc)
        return "memory"


def query_vectors(
    kind: str,
    query_embedding: Sequence[float],
    candidate_ids: Sequence[int],
    limit: int,
) -> tuple[list[tuple[int, float]], str]:
    """在候选 ID 范围内查询相似向量，返回 [(记录 ID, 相似度 0..1)]。"""
    records = [int(record_id) for record_id in candidate_ids]
    if not records or limit <= 0:
        return [], active_engine()

    top_k = min(int(limit), len(records))
    collection = _collection(kind, len(query_embedding))
    if collection is not None:
        try:
            result = collection.query(  # type: ignore[attr-defined]
                query_embeddings=[[float(value) for value in query_embedding]],
                n_results=top_k,
                where={"record_id": {"$in": records}},
                include=["distances"],
            )
            raw_ids = (result.get("ids") or [[]])[0]
            raw_distances = (result.get("distances") or [[]])[0]
            similarities: list[tuple[int, float]] = []
            for raw_id, raw_distance in zip(raw_ids, raw_distances):
                try:
                    similarity = max(0.0, min(1.0, 1.0 - float(raw_distance)))
                    similarities.append((int(raw_id), similarity))
                except (TypeError, ValueError):
                    continue
            similarities.sort(key=lambda pair: (-pair[1], pair[0]))
            return similarities[:top_k], "chroma"
        except Exception as exc:  # noqa: BLE001 - 查询失败时降级为内存检索
            logger.warning("ChromaDB 向量查询失败，将使用内存向量检索: %s", exc)

    memory = _MEMORY.get(kind, {})
    similarities = []
    for record_id in records:
        vector = memory.get(record_id)
        if vector is None:
            continue
        similarities.append((record_id, _cosine(query_embedding, vector)))
    similarities.sort(key=lambda pair: (-pair[1], pair[0]))
    return similarities[:top_k], "memory"
