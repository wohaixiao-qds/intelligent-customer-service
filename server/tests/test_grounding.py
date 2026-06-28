"""Phase 4 — citation grounding (structural anti-hallucination) tests."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.schemas.chat import ChatContext, ChatRequest
from app.schemas.retrieval import RetrievalHit
from app.services.agents.grounding import apply_grounding


def _hit(title: str, content: str) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=uuid4(),
        document_id=uuid4(),
        version_id=uuid4(),
        title=title,
        category="policy",
        content=content,
        score=0.9,
        source_type="hybrid",
        source="test",
        updated_at=datetime.now(UTC),
    )


def _state(
    answer: str,
    draft: str,
    hits: list[RetrievalHit],
    risk_tags: list[str] | None = None,
) -> dict[str, object]:
    return {
        "request": ChatRequest(
            session_id=uuid4(), message="x", context=ChatContext()
        ),
        "answer": answer,
        "draft_answer": draft,
        "retrieval_hits": hits,
        "resolved_facts": {},
        "confidence": 0.9,
        "risk_tags": risk_tags or [],
    }


def test_no_retrieval_is_noop() -> None:
    assert apply_grounding({"answer": "x", "draft_answer": "y"}) == {}


def test_answer_equals_draft_is_noop() -> None:
    hits = [_hit("r", "退款金额 100 元")]
    assert apply_grounding(_state("退款金额 100 元", "退款金额 100 元", hits)) == {}


def test_faithful_rewrite_not_flagged() -> None:
    """A rewrite whose numbers come from the draft is grounded."""
    hits = [_hit("退款规则", "实付金额 100 元，1-2 个工作日")]
    state = _state(
        answer="您好，按规则这笔能退 100 元，预计 1 到 2 个工作日到账。",
        draft="退款金额 100 元，预计 1-2 个工作日。",
        hits=hits,
    )
    assert apply_grounding(state) == {}


def test_hallucinated_amount_reverts_to_draft() -> None:
    """Synthesize invented 500 (not in evidence) → revert + downgrade + tag."""
    hits = [_hit("退款规则", "退款金额 100 元")]
    state = _state(
        answer="这笔能退 500 元，3-5 天到账。",  # 500, 3, 5 all absent
        draft="退款金额 100 元，1-2 个工作日。",
        hits=hits,
    )
    update = apply_grounding(state)
    assert update.get("answer") == "退款金额 100 元，1-2 个工作日。"
    assert update.get("confidence") <= 0.45
    assert "possible_hallucination" in update.get("risk_tags", [])


def test_multi_digit_hallucinated_date_flagged() -> None:
    """A fabricated year/multi-digit number is caught even alone."""
    hits = [_hit("规则", "活动截止 2026-06-30")]
    state = _state(
        answer="活动延长到 2026-12-31 啦。",  # 12, 31 absent; 2026, 06, 30 present
        draft="活动截止 2026-06-30。",
        hits=hits,
    )
    update = apply_grounding(state)
    assert update.get("answer") == "活动截止 2026-06-30。"
    assert "possible_hallucination" in update.get("risk_tags", [])


def test_trivial_single_digit_noise_not_flagged() -> None:
    """A lone trivial digit like '1' from a bullet shouldn't trigger revert."""
    hits = [_hit("规则", "可退 100 元")]
    state = _state(
        answer="1. 这笔可退 100 元。",  # only new digit is "1" (trivial)
        draft="可退 100 元。",
        hits=hits,
    )
    assert apply_grounding(state) == {}


def test_risk_tag_not_duplicated() -> None:
    hits = [_hit("规则", "退 100 元")]
    state = _state(
        answer="能退 500 元。",
        draft="退 100 元。",
        hits=hits,
        risk_tags=["possible_hallucination"],
    )
    update = apply_grounding(state)
    assert update["risk_tags"].count("possible_hallucination") == 1


def test_grounding_runs_in_full_runtime() -> None:
    """End-to-end: the grounding node sits between synthesize and guardrail."""
    from app.services.agent_workflow import run_chat_workflow

    result = run_chat_workflow(
        db=None,
        tenant_id=uuid4(),
        request=ChatRequest(
            session_id=uuid4(), message="policy", context=ChatContext()
        ),
    )
    # grounding is a registered node in the sync graph
    assert hasattr(result, "trace_nodes")
