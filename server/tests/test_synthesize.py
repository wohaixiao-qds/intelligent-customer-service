"""Phase 2 — Synthesize unified expression layer tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.core.config import settings
from app.schemas.chat import ChatContext, ChatRequest
from app.services.agents.state import AgentState
from app.services.agents.synthesize import synthesize


def _state(draft: str = "请提供订单号。", *, facts=None) -> AgentState:
    return {
        "request": ChatRequest(session_id=uuid4(), message="查物流", context=ChatContext()),
        "normalized_query": "查物流",
        "draft_answer": draft,
        "resolved_facts": facts or {},
        "recent_messages": [],
    }


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.output_text = text


def _fake_gateway(text: str):
    return SimpleNamespace(generate=lambda *a, **k: _FakeResponse(text))


def test_synthesize_is_noop_when_flag_off() -> None:
    with patch.object(settings, "agent_synthesize_llm_enabled", False):
        assert synthesize(_state()) == {}


def test_synthesize_rewrites_draft_when_flag_on() -> None:
    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.get_model_gateway",
        lambda: _fake_gateway("您好～方便把订单号发我一下吗？我帮您查最新物流。"),
    ):
        update = synthesize(_state("请提供订单号。"))
    assert update == {"answer": "您好～方便把订单号发我一下吗？我帮您查最新物流。"}


def test_synthesize_fails_safe_on_gateway_error() -> None:
    def _raise(*a, **k):
        raise OSError("backend down")

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.get_model_gateway",
        lambda: SimpleNamespace(generate=_raise),
    ):
        assert synthesize(_state()) == {}


def test_synthesize_noop_on_empty_draft() -> None:
    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.get_model_gateway",
        lambda: _fake_gateway("should not be used"),
    ):
        assert synthesize(_state(draft="   ")) == {}


def test_synthesize_noop_on_empty_reply() -> None:
    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.get_model_gateway",
        lambda: _fake_gateway("   "),
    ):
        assert synthesize(_state()) == {}


def test_synthesize_fails_safe_on_missing_prompt_template() -> None:
    """C1 regression: a missing prompt must not crash the turn."""
    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.synthesize.render_prompt", side_effect=KeyError("no template")
    ):
        assert synthesize(_state()) == {}


def test_synthesize_picks_empathetic_persona_for_angry_emotion() -> None:
    """Phase 4: frustrated/angry/urgent users get the empathetic persona."""
    from app.services.agents.synthesize import _select_persona

    assert _select_persona({"emotion": "calm"}) == settings.agent_persona
    assert _select_persona({}) == settings.agent_persona
    for emotion in ("frustrated", "angry", "urgent"):
        assert _select_persona({"emotion": emotion}) == settings.agent_persona_empathetic


def test_select_persona_high_urgency_routes_to_empathetic() -> None:
    """m1 fix: urgency is consumed — calm + high urgency still gets empathetic."""
    from app.services.agents.synthesize import _select_persona

    # calm + low urgency → default
    assert _select_persona({"emotion": "calm", "urgency": 0.2}) == settings.agent_persona
    # calm + high urgency → empathetic (兑现 prompt: urgency 影响语气)
    assert _select_persona({"emotion": "calm", "urgency": 0.9}) == settings.agent_persona_empathetic
    # urgency boundary
    assert _select_persona({"emotion": "calm", "urgency": 0.8}) == settings.agent_persona_empathetic


def test_chitchat_uses_generation_prompt_not_rewrite() -> None:
    """Chitchat is synthesize-FIRST: build_synthesize_request returns a
    generation request (synthesize_chitchat template), not a draft-rewrite
    request, so "谢谢" won't be forced into a greeting template."""
    from app.services.agents.synthesize import build_synthesize_request

    state = {
        "request": ChatRequest(
            session_id=uuid4(), message="好的谢谢", context=ChatContext()
        ),
        "normalized_query": "好的谢谢",
        "dialog_act": "chitchat",
        "understand_reason": "用户表示感谢",
        "draft_answer": "嗯嗯，在的～有什么问题",  # greeting fallback
        "resolved_facts": {},
        "recent_messages": [],
    }
    with patch.object(settings, "agent_synthesize_llm_enabled", True):
        built = build_synthesize_request(state)
    assert built is not None
    llm_request, _draft = built
    # The generation prompt carries the understand reason, NOT a draft-rewrite.
    system_prompt = llm_request.messages[0].content
    assert "表示感谢" in system_prompt
    assert "draft_answer" not in system_prompt  # not the rewrite template


def test_chitchat_off_falls_back_to_greeting_template() -> None:
    """Synthesize off → chitchat reply stays the deterministic greeting."""
    from app.services.agents.synthesize import synthesize

    state = {
        "request": ChatRequest(
            session_id=uuid4(), message="好的谢谢", context=ChatContext()
        ),
        "normalized_query": "好的谢谢",
        "dialog_act": "chitchat",
        "draft_answer": "嗯嗯，在的～有什么问题",
        "resolved_facts": {},
        "recent_messages": [],
    }
    with patch.object(settings, "agent_synthesize_llm_enabled", False):
        assert synthesize(state) == {}  # no-op, template stays
