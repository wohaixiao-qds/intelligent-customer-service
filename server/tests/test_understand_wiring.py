"""Phase 1 consumption wiring — full-runtime short-circuit tests.

Drives the real runtime graph with the understand flag on and an injected
gateway, proving the LLM judgement actually routes the turn (clarify
short-circuits to a direct reply using the LLM's one_question; execute
still proceeds into the business chain).
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.core.config import settings
from app.schemas.chat import ChatContext, ChatRequest
from app.services.agent_workflow import run_chat_workflow


class _FakeResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


def _gateway_returning(payload: dict):
    text = json.dumps(payload, ensure_ascii=False)
    return SimpleNamespace(generate=lambda *a, **k: _FakeResponse(text))


def _run(message: str, payload: dict):
    request = ChatRequest(session_id=uuid4(), message=message, context=ChatContext())
    with patch.object(settings, "agent_understand_llm_enabled", True), patch(
        "app.services.agents.understand.get_model_gateway",
        lambda: _gateway_returning(payload),
    ), patch.object(settings, "agent_synthesize_llm_enabled", False):
        # synthesize is disabled here so the assertion sees the deterministic
        # template reply, independent of the .env synthesize flag.
        return run_chat_workflow(db=None, tenant_id=uuid4(), request=request)


def test_clarify_short_circuits_to_llm_question() -> None:
    # Bare entity, no prior ask → understand says clarify with a question.
    payload = {
        "dialog_act": "clarify",
        "intent": "unknown",
        "facts": {"order_id": "A12345"},
        "ready_to_execute": False,
        "one_question": "想查物流、退款还是发起售后？",
        "continue_strength": "none",
        "confidence": 0.8,
        "reason": "只甩了一个单号",
    }
    result = _run("订单号 A12345", payload)
    assert result.response.action == "clarify"
    assert "想查物流、退款还是发起售后？" in result.response.answer
    # Business chain (router/decision/tool) must be skipped on short-circuit.
    node_names = {node.node_name for node in result.trace_nodes}
    assert "understand" in node_names
    assert "router" not in node_names
    assert "decision" not in node_names


def test_identity_short_circuits_to_reply() -> None:
    payload = {
        "dialog_act": "identity",
        "intent": "unknown",
        "facts": {},
        "ready_to_execute": False,
        "one_question": "",
        "continue_strength": "none",
        "confidence": 0.9,
        "reason": "身份确认",
    }
    result = _run("你是机器人吗", payload)
    assert result.response.action == "reply"
    assert "智能客服" in result.response.answer


def test_low_confidence_conversation_act_still_short_circuits() -> None:
    # Option A: conversation acts trust the act classification, NOT the
    # model's self-rated confidence (which is garbage for zero-intent inputs —
    # the model conflates "no intent" with "uncertain"). A low-confidence
    # clarify must still short-circuit, not fall back to the tone-deaf rule
    # generic clarify.
    payload = {
        "dialog_act": "clarify",
        "intent": "unknown",
        "facts": {},
        "ready_to_execute": False,
        "one_question": "想干嘛？",
        "continue_strength": "none",
        "confidence": 0.3,
        "reason": "不确定",
    }
    result = _run("嗯", payload)
    node_names = {node.node_name for node in result.trace_nodes}
    assert "understand" in node_names
    assert "router" not in node_names  # short-circuited, did NOT fall through


def test_chitchat_zero_confidence_short_circuits() -> None:
    # Regression for the exact "你好" bug: model correctly says chitchat but
    # self-rates confidence 0.0 ("no intent"). Must still short-circuit to the
    # greeting reply, not the rule generic clarify.
    payload = {
        "dialog_act": "chitchat",
        "intent": "unknown",
        "emotion": "calm",
        "urgency": 0.0,
        "facts": {},
        "ready_to_execute": False,
        "one_question": "",
        "continue_strength": "none",
        "confidence": 0.0,
        "reason": "问候语",
    }
    result = _run("你好", payload)
    node_names = {node.node_name for node in result.trace_nodes}
    assert "router" not in node_names  # short-circuited
    assert result.response.action == "reply"


def test_execute_proceeds_into_business_chain() -> None:
    payload = {
        "dialog_act": "execute",
        "intent": "order_tracking",
        "facts": {"order_id": "A12345"},
        "ready_to_execute": True,
        "one_question": "",
        "continue_strength": "hard",
        "confidence": 0.85,
        "reason": "明确查物流",
    }
    result = _run("帮我查 A12345 的物流", payload)
    node_names = {node.node_name for node in result.trace_nodes}
    assert "router" in node_names  # execute → business chain as before
