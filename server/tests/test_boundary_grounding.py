"""Phase 4 — boundary grounding regression tests.

Boundary (and other policy-locked) replies must NOT be rewritten by synthesize,
so small models can't invent out-of-scope suggestions (e.g. "去官方票务网站").
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.core.config import settings
from app.schemas.chat import ChatContext, ChatRequest
from app.services.agents.response import build_response
from app.services.agents.synthesize import synthesize


def _boundary_state() -> dict[str, object]:
    request = ChatRequest(
        session_id=uuid4(), message="帮我订个外卖", context=ChatContext()
    )
    return {
        "request": request,
        "normalized_query": "帮我订个外卖",
        "dialog_act": "boundary",
        "understand_confidence": 0.9,
        "understand_reason": "越界",
        "resolved_facts": {},
        "recent_messages": [],
    }


def test_boundary_response_locks_answer() -> None:
    with patch.object(settings, "agent_understand_llm_enabled", True):
        update = build_response(_boundary_state())
    assert update is not None
    assert update.get("locked_answer") is True
    assert "超出" in update["answer"]


def test_synthesize_skips_locked_answer() -> None:
    """synthesize must not call the LLM when locked_answer is set."""
    state = {
        "request": ChatRequest(
            session_id=uuid4(), message="帮我订个外卖", context=ChatContext()
        ),
        "normalized_query": "帮我订个外卖",
        "draft_answer": "这部分超出了我能帮到的范围。",
        "locked_answer": True,
        "resolved_facts": {},
        "recent_messages": [],
    }
    called = {"n": 0}

    def _gateway():
        class _G:
            def generate(self, *a, **k):
                called["n"] += 1
                return SimpleNamespace(output_text="should not be used")

        return _G()

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.get_model_gateway", _gateway
    ):
        result = synthesize(state)
    assert result == {}
    assert called["n"] == 0  # LLM never called on a locked reply


def test_clarify_is_not_locked() -> None:
    """Only boundary is locked; clarify still flows to synthesize normally."""
    request = ChatRequest(
        session_id=uuid4(), message="订单号 A12345", context=ChatContext()
    )
    state = {
        "request": request,
        "normalized_query": "订单号 A12345",
        "dialog_act": "clarify",
        "one_question": "您是想查物流还是退款？",
        "understand_confidence": 0.8,
        "resolved_facts": {},
        "recent_messages": [],
    }
    with patch.object(settings, "agent_understand_llm_enabled", True):
        update = build_response(state)
    assert update is not None
    assert "locked_answer" not in update
    assert "物流" in update["answer"]
