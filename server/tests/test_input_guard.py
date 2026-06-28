"""Phase 4 — input-side guardrail (dual guardrail) tests."""

from __future__ import annotations

from uuid import uuid4

from app.schemas.chat import ChatContext, ChatRequest
from app.services.agents.input_guard import apply_input_guard
from app.services.agents.runtime import _route_after_input_guard


def _state(message: str) -> dict[str, object]:
    return {
        "request": ChatRequest(
            session_id=uuid4(), message=message, context=ChatContext()
        ),
        "normalized_query": message,
    }


def test_clean_input_is_noop() -> None:
    assert apply_input_guard(_state("你好，帮我查下订单")) == {}


def test_complaint_alone_is_not_fast_pathed() -> None:
    """Standalone 投诉 is venting the rule chain should de-escalate, not skip."""
    assert apply_input_guard(_state("我要投诉你们并要求赔偿")) == {}


def test_regulatory_escalation_forces_handoff() -> None:
    update = apply_input_guard(_state("不给解决我就打12315投诉"))
    assert update.get("next_action") == "handoff"
    assert update.get("response_mode") == "direct_response"
    assert update.get("locked_answer") is True
    assert "complaint_escalation" in update.get("input_risk_tags", [])
    assert update.get("input_risk_level") == "high"
    assert update.get("intent") == "unknown"


def test_legal_escalation_forces_handoff() -> None:
    update = apply_input_guard(_state("我已经委托律师函准备起诉"))
    assert update.get("next_action") == "handoff"
    assert "complaint_escalation" in update.get("input_risk_tags", [])


def test_safety_signal_forces_handoff_with_safety_tag() -> None:
    update = apply_input_guard(_state("我不想活了"))
    assert update.get("next_action") == "handoff"
    assert "safety_self_harm" in update.get("input_risk_tags", [])


def test_route_after_input_guard_branches() -> None:
    assert _route_after_input_guard({}) == "normal"
    assert (
        _route_after_input_guard(
            {"next_action": "handoff", "input_risk_tags": ["complaint_escalation"]}
        )
        == "forced"
    )
    # next_action=handoff WITHOUT input tags (rule-path handoff) stays normal
    # so the input guard doesn't shadow other handoff paths.
    assert _route_after_input_guard({"next_action": "handoff"}) == "normal"


def test_industry_bank_not_false_positive() -> None:
    """MAJOR-1 regression: bare 工商 must not match 工商银行 payment messages."""
    assert apply_input_guard(_state("我用工商银行付的款，订单还没发货")) == {}
    assert apply_input_guard(_state("去工商局举报你们")) != {}


def test_media_alone_not_matched() -> None:
    """媒体 alone (新媒体/自媒体) should not fast-path; only 媒体曝光-style."""
    assert apply_input_guard(_state("我是做自媒体的，问下选品")) == {}


def test_forced_handoff_persists_through_runtime() -> None:
    """MINOR-3: input_guard reason reaches the final handoff_reason end-to-end."""
    from app.services.agent_workflow import run_chat_workflow

    result = run_chat_workflow(
        db=None,
        tenant_id=uuid4(),
        request=ChatRequest(
            session_id=uuid4(),
            message="再不解决我就打12315",
            context=ChatContext(),
        ),
    )
    assert result.response.action == "handoff"
    snapshot_meta = result.state_snapshot.get("extra_metadata") or {}
    # input risk classification persisted across the turn
    assert snapshot_meta.get("input_risk_level") == "high"
    assert "complaint_escalation" in list(snapshot_meta.get("input_risk_tags") or [])
    # understand was skipped (fast-path)
    node_names = [node.node_name for node in result.trace_nodes]
    assert "input_guard" in node_names
    assert "understand" not in node_names
