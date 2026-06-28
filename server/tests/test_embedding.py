from pathlib import Path

from app.core.config import settings
from app.services import embedding as embedding_module
from app.services.embedding import embed_text


def test_embed_text_is_deterministic() -> None:
    first = embed_text("退换货规则")
    second = embed_text("退换货规则")

    assert first == second
    assert len(first) == settings.embedding_dimension


def test_embed_text_is_normalized() -> None:
    vector = embed_text("优惠券和退款规则")
    norm = sum(value * value for value in vector)

    assert 0.99 <= norm <= 1.01


def test_resolve_model_source_prefers_local_snapshot(tmp_path: Path, monkeypatch) -> None:
    cache_root = tmp_path / "hf"
    repo_dir = cache_root / "models--BAAI--bge-small-zh-v1.5"
    ref_dir = repo_dir / "refs"
    snapshot_dir = repo_dir / "snapshots" / "revision-1"
    ref_dir.mkdir(parents=True)
    snapshot_dir.mkdir(parents=True)
    (ref_dir / "main").write_text("revision-1\n", encoding="utf-8")

    monkeypatch.setenv("HF_HUB_CACHE", str(cache_root))

    source = embedding_module._resolve_model_source("BAAI/bge-small-zh-v1.5")

    assert source == str(snapshot_dir)


def test_warmup_embedding_model_returns_false_when_model_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(embedding_module, "_get_model", lambda: None)

    assert embedding_module.warmup_embedding_model() is False
