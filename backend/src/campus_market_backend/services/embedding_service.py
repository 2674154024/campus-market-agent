"""语义向量服务。

优先使用本地 BGE 中文模型（sentence-transformers）；模型目录不存在、依赖未安装
或加载失败时，自动降级为确定性的中文字符/二元组哈希向量，保证检索链路可用。
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
from collections.abc import Sequence

from campus_market_backend.core.config import settings

logger = logging.getLogger(__name__)

HASH_DIMENSION = 384

_MODEL: object | None = None
_LOAD_FAILED = False
_LOCK = threading.Lock()


def reset_embedding_cache() -> None:
    """清空已加载的模型和失败标记（主要供测试使用）。"""
    global _MODEL, _LOAD_FAILED
    with _LOCK:
        _MODEL = None
        _LOAD_FAILED = False


def _hash_tokens(text: str) -> list[str]:
    normalized = text.strip().lower()
    if not normalized:
        return []
    tokens = re.findall(r"[a-z0-9]+", normalized)
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", normalized)
    tokens.extend(cjk_chars)
    tokens.extend(cjk_chars[index] + cjk_chars[index + 1] for index in range(len(cjk_chars) - 1))
    return tokens


def _hash_embed_one(text: str) -> list[float]:
    vector = [0.0] * HASH_DIMENSION
    for token in _hash_tokens(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % HASH_DIMENSION
        vector[index] += 1.0 if (value >> 8) & 1 else -1.0

    norm = sum(value * value for value in vector) ** 0.5
    if norm == 0.0:
        digest = hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest, "big") % HASH_DIMENSION
        vector[index] = 1.0
        norm = 1.0
    return [value / norm for value in vector]


def _try_load_bge() -> object | None:
    global _MODEL, _LOAD_FAILED
    if _MODEL is not None:
        return _MODEL
    if _LOAD_FAILED:
        return None

    model_path = settings.embedding_model_path
    if not model_path.is_dir() or not (model_path / "config.json").is_file():
        logger.warning(
            "未找到本地 Embedding 模型目录 %s，将使用哈希向量降级",
            model_path,
        )
        _LOAD_FAILED = True
        return None

    try:
        from sentence_transformers import SentenceTransformer

        with _LOCK:
            if _MODEL is None:
                _MODEL = SentenceTransformer(
                    str(model_path),
                    device="cpu",
                    local_files_only=True,
                )
    except Exception as exc:  # noqa: BLE001 - 依赖缺失、模型损坏都走降级
        logger.warning("本地 BGE 模型加载失败，将使用哈希向量降级: %s", exc)
        _LOAD_FAILED = True
        return None
    return _MODEL


def resolve_provider() -> str:
    """返回本次实际可用的向量提供方：bge 或 hash。"""
    requested = (settings.embedding_provider or "auto").strip().lower()
    if requested == "hash":
        return "hash"
    if requested not in {"auto", "bge"}:
        logger.warning("未知 EMBEDDING_PROVIDER=%s，按 auto 处理", requested)
    if _try_load_bge() is not None:
        return "bge"
    return "hash"


def embed_texts(texts: Sequence[str]) -> tuple[list[list[float]], str]:
    """批量生成向量，返回 (向量列表, 实际提供方)。"""
    values = [str(text or "") for text in texts]
    if not values:
        return [], resolve_provider()

    provider = resolve_provider()
    if provider == "bge":
        model = _try_load_bge()
        if model is not None:
            try:
                encoded = model.encode(  # type: ignore[attr-defined]
                    values,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                    batch_size=32,
                )
                return [[float(value) for value in row] for row in encoded], "bge"
            except Exception as exc:  # noqa: BLE001 - 编码失败时降级
                logger.warning("BGE 向量编码失败，将使用哈希向量降级: %s", exc)

    return [_hash_embed_one(text) for text in values], "hash"
