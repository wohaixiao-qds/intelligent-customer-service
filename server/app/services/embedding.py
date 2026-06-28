from __future__ import annotations

import math
import os
import threading
from hashlib import blake2b
from pathlib import Path

from app.core.config import settings

_model_lock = threading.Lock()
_model = None
_model_unavailable = False
_resolved_model_source: str | None = None


def _resolve_model_source(model_name: str) -> str:
    """优先命中本地 HF snapshot，避免冷启动时再次探测远端。"""

    expanded = Path(model_name).expanduser()
    if expanded.exists():
        return str(expanded)

    cache_home = Path(
        os.getenv("HF_HUB_CACHE")
        or os.getenv("HUGGINGFACE_HUB_CACHE")
        or (Path.home() / ".cache" / "huggingface" / "hub")
    )
    repo_dir = cache_home / f"models--{model_name.replace('/', '--')}"
    ref_file = repo_dir / "refs" / "main"
    if not ref_file.exists():
        return model_name

    revision = ref_file.read_text(encoding="utf-8").strip()
    if not revision:
        return model_name

    snapshot_dir = repo_dir / "snapshots" / revision
    if snapshot_dir.exists():
        return str(snapshot_dir)
    return model_name


def _get_model():
    """懒加载单例 SentenceTransformer，避免每次调用重复加载模型权重。"""

    global _model, _model_unavailable, _resolved_model_source
    if _model is not None:
        return _model
    if _model_unavailable:
        return None

    with _model_lock:
        if _model is not None:
            return _model

        try:
            from sentence_transformers import SentenceTransformer
        except ModuleNotFoundError:
            _model_unavailable = True
            return None

        model_name = os.getenv(
            "EMBEDDING_MODEL_NAME",
            "BAAI/bge-small-zh-v1.5",
        )
        model_source = _resolve_model_source(model_name)
        _resolved_model_source = model_source
        _model = SentenceTransformer(model_source)
    return _model


def warmup_embedding_model() -> bool:
    """启动时预热 embedding 模型，减少首问冷启动延迟。"""

    model = _get_model()
    if model is None:
        return False
    model.encode(["embedding warmup"], normalize_embeddings=True)
    return True


def get_embedding_model_source() -> str | None:
    return _resolved_model_source


def _hash_index(token: str, *, salt: bytes) -> int:
    digest = blake2b(token.encode("utf-8"), digest_size=8, salt=salt).digest()
    return int.from_bytes(digest, "big") % settings.embedding_dimension


def _fallback_encode(text: str) -> list[float]:
    collapsed = "".join(text.split())
    if not collapsed:
        return [0.0] * settings.embedding_dimension

    vector = [0.0] * settings.embedding_dimension
    for token, weight in _iter_fallback_tokens(collapsed):
        index = _hash_index(token, salt=b"embedidx1")
        sign = 1.0 if _hash_index(token, salt=b"embedsig") % 2 == 0 else -1.0
        vector[index] += weight * sign

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return [0.0] * settings.embedding_dimension
    return [value / norm for value in vector]


def _iter_fallback_tokens(text: str):
    yield text, 0.5
    for char in text:
        yield char, 1.0
    if len(text) == 1:
        return
    for index in range(len(text) - 1):
        yield text[index : index + 2], 1.5


def embed_text(text: str) -> list[float]:
    """用 bge-small-zh-v1.5 生成归一化向量。

    查询与文档对称编码（不加 query 前缀），保持原签名，供
    knowledge_service 写入文档与 retrieval_service 编码查询共用。
    """

    normalized = (text or "").strip()
    if not normalized:
        return [0.0] * settings.embedding_dimension

    model = _get_model()
    if model is None:
        return _fallback_encode(normalized)
    vector = model.encode([normalized], normalize_embeddings=True)[0]
    return [float(value) for value in vector]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量编码，供 reindex 文档时使用。"""

    cleaned = [(text or "").strip() for text in texts]
    if not any(cleaned):
        return [[0.0] * settings.embedding_dimension for _ in texts]

    model = _get_model()
    if model is None:
        return [_fallback_encode(text) for text in cleaned]
    vectors = model.encode(cleaned, normalize_embeddings=True)
    return [[float(value) for value in vector] for vector in vectors]
