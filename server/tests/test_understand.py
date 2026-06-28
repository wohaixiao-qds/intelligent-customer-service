"""Phase 1 — Understand LLM layer tests.

Covers the three contracts: feature-flag transparency (off ⇒ no-op), correct
structured output when on, fail-safe on LLM/parse errors, and deterministic
fact override over stochastic LLM facts.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from app.core.config import settings
from app.schemas.chat import ChatContext, ChatContextMessage, ChatRequest
from app.services.agents.state import AgentState
from app.services.agents.understand import understand


def _state(message: str, *, resolved_facts: dict | None = None, missing=None, recent=None) -> AgentState:
    return {
        "request": ChatRequest(
            session_id=None,
            message=message,
            context=ChatContext(
                recent_messages=[
                    ChatContextMessage(role=m["role"], content=m["content"]) for m in (recent or [])
                ]
            ),
        ),
        "normalized_query": message,
        "resolved_facts": resolved_facts or {},
        "missing_slots": missing or [],
        "recent_messages": recent or [],
    }


class _FakeResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


def _fake_gateway(payload: dict):
    return SimpleNamespace(generate=lambda *a, **k: _FakeResponse(__import__("json").dumps(payload, ensure_ascii=False)))


def test_understand_is_noop_when_flag_off() -> None:
    with patch.object(settings, "agent_understand_llm_enabled", False):
        assert understand(_state("订单号 A12345")) == {}


def test_understand_classifies_identity() -> None:
    payload = {
        "dialog_act": "identity",
        "intent": "unknown",
        "facts": {},
        "ready_to_execute": False,
        "one_question": "",
        "continue_strength": "none",
        "confidence": 0.9,
        "reason": "用户在确认身份",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        update = understand(_state("你是机器人吗"))
    assert update["dialog_act"] == "identity"
    assert update["understand_confidence"] == 0.9
    assert update["understand_reason"] == "用户在确认身份"
    assert "one_question" not in update  # empty question is dropped


def test_understand_bare_entity_is_clarify() -> None:
    payload = {
        "dialog_act": "clarify",
        "intent": "unknown",
        "facts": {"order_id": "A12345"},
        "ready_to_execute": False,
        "one_question": "想查物流、退款还是发起售后？",
        "continue_strength": "none",
        "confidence": 0.7,
        "reason": "只甩了一个单号",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        update = understand(_state("订单号 A12345"))
    assert update["dialog_act"] == "clarify"
    assert update["one_question"] == "想查物流、退款还是发起售后？"
    assert update["ready_to_execute"] is False


def test_understand_merges_facts_with_deterministic_override() -> None:
    # Regex already extracted order_id=A12345; LLM hallucinated order_id=X999.
    payload = {
        "dialog_act": "execute",
        "intent": "order_tracking",
        "facts": {"order_id": "X999"},  # wrong, stochastic
        "ready_to_execute": True,
        "one_question": "",
        "continue_strength": "hard",
        "confidence": 0.8,
        "reason": "明确要查物流",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        update = understand(_state("A12345 查物流", resolved_facts={"order_id": "A12345"}))
    facts = update["understand_facts"]
    assert facts["order_id"] == "A12345"  # deterministic wins
    assert update["ready_to_execute"] is True
    assert update["continue_strength"] == "hard"


def test_understand_fails_safe_on_invalid_json() -> None:
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway",
        lambda: SimpleNamespace(generate=lambda *a, **k: _FakeResponse("not json")),
    ):
        assert understand(_state("hi")) == {}


def test_understand_fails_safe_on_gateway_error() -> None:
    def _raise(*a, **k):
        raise OSError("backend down")

    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway",
        lambda: SimpleNamespace(generate=_raise),
    ):
        assert understand(_state("hi")) == {}


def test_understand_rejects_unknown_dialog_act() -> None:
    payload = {
        "dialog_act": "teleport",  # invalid
        "intent": "unknown",
        "facts": {},
        "ready_to_execute": False,
        "one_question": "",
        "continue_strength": "none",
        "confidence": 0.5,
        "reason": "",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        assert understand(_state("hi")) == {}


def test_understand_fails_safe_on_missing_prompt_template() -> None:
    """C1 regression: a missing/misconfigured prompt must not crash the turn."""
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.render_prompt", side_effect=KeyError("no template")
    ):
        assert understand(_state("hi")) == {}


def test_understand_carries_emotion_and_urgency() -> None:
    """Phase 4: emotion/urgency from the LLM reach state."""
    payload = {
        "dialog_act": "clarify",
        "intent": "unknown",
        "emotion": "angry",
        "urgency": 0.8,
        "facts": {},
        "ready_to_execute": False,
        "one_question": "到底退不退？",
        "continue_strength": "none",
        "confidence": 0.7,
        "reason": "用户语气激烈",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        update = understand(_state("到底退不退"))
    assert update["emotion"] == "angry"
    assert update["urgency"] == 0.8


def test_understand_defaults_emotion_when_invalid() -> None:
    payload = {
        "dialog_act": "chitchat",
        "intent": "unknown",
        "emotion": "furious",  # not in enum
        "urgency": 5.0,  # out of range → clamped
        "facts": {},
        "ready_to_execute": False,
        "one_question": "",
        "continue_strength": "none",
        "confidence": 0.7,
        "reason": "",
    }
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        update = understand(_state("hi"))
    assert update["emotion"] == "calm"
    assert update["urgency"] == 1.0
