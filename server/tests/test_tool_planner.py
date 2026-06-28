from app.services.agents.tool_planner import plan_tools


def test_tool_planner_builds_logistics_call_from_policy() -> None:
    state = plan_tools(
        {
            "scenario": "order_tracking",
            "resolved_facts": {
                "order_id": "A123456",
                "tracking_no": "SF1234567890",
            },
        }
    )

    assert state["tool_status"] == "planned"
    assert state["tool_calls"][0]["tool_name"] == "query_logistics"
    assert state["tool_calls"][0]["arguments"]["tracking_no"] == "SF1234567890"


def test_tool_planner_builds_account_order_lookup_call() -> None:
    state = plan_tools(
        {
            "scenario": "account_order_list_lookup",
            "resolved_facts": {
                "account_user_id": "user-123",
            },
        }
    )

    assert state["tool_status"] == "planned"
    assert state["tool_calls"][0]["tool_name"] == "query_account_orders"
    assert state["tool_calls"][0]["arguments"]["account_user_id"] == "user-123"


def test_tool_planner_builds_after_sales_progress_call() -> None:
    state = plan_tools(
        {
            "selected_skill": "after_sales",
            "scenario": "after_sales_progress",
            "resolved_facts": {
                "after_sales_case_id": "AS20260626001",
                "order_id": "A20260626001",
            },
        }
    )

    assert state["tool_status"] == "planned"
    assert state["tool_calls"][0]["tool_name"] == "query_after_sales_case"
    assert state["tool_calls"][0]["arguments"]["after_sales_case_id"] == "AS20260626001"
    assert state["tool_calls"][0]["timeout_ms"] == 3000
    assert state["tool_calls"][0]["max_retries"] == 1
    assert state["tool_calls"][0]["fallback_action"] == "handoff"


def test_tool_planner_blocks_tool_outside_selected_skill_boundary() -> None:
    state = plan_tools(
        {
            "selected_skill": "after_sales",
            "scenario": "order_tracking",
            "resolved_facts": {
                "order_id": "A123456",
                "tracking_no": "SF1234567890",
            },
        }
    )

    assert state["tool_status"] == "not_needed"
    assert state["tool_calls"] == []


# --- Phase 4: LLM tool planner --------------------------------------------

import json  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest.mock import patch  # noqa: E402
from uuid import uuid4  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.schemas.chat import ChatContext, ChatRequest  # noqa: E402


def _llm_state(message: str, facts: dict | None = None, scenario: str = "order_tracking") -> dict:
    return {
        "request": ChatRequest(
            session_id=uuid4(), message=message, context=ChatContext()
        ),
        "normalized_query": message,
        "resolved_facts": facts or {},
        "scenario": scenario,
    }


class _FakeResponse:
    def __init__(self, payload):
        self.output_text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)


def _fake_gateway(payload):
    return SimpleNamespace(generate=lambda *a, **k: _FakeResponse(payload))


def test_llm_picks_tool_with_deterministic_values() -> None:
    payload = {"tool_name": "query_logistics", "argument_keys": ["order_id"], "reason": "查物流"}
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        out = plan_tools(_llm_state("帮我查物流", {"order_id": "A12345"}))
    calls = out["tool_calls"]
    assert len(calls) == 1
    assert calls[0]["tool_name"] == "query_logistics"
    assert calls[0]["arguments"] == {"order_id": "A12345"}  # value from facts, not LLM


def test_llm_cannot_invent_argument_values() -> None:
    """LLM asks for a fact key that isn't present → dropped, no fabrication."""
    payload = {"tool_name": "query_logistics", "argument_keys": ["order_id", "tracking_no"], "reason": ""}
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        out = plan_tools(_llm_state("查物流", {"order_id": "A12345"}))
    assert out["tool_calls"][0]["arguments"] == {"order_id": "A12345"}
    assert "tracking_no" not in out["tool_calls"][0]["arguments"]


def test_llm_argument_keys_whitelisted_to_tool_fields() -> None:
    """MINOR-2: a key not in the tool's argument_fields is dropped even if it
    exists in resolved_facts (LLM can't smuggle unrelated fields)."""
    payload = {
        "tool_name": "query_logistics",
        "argument_keys": ["order_id", "refund_id"],  # refund_id isn't a logistics arg
        "reason": "",
    }
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        out = plan_tools(
            _llm_state("查物流", {"order_id": "A12345", "refund_id": "R999"})
        )
    assert out["tool_calls"][0]["arguments"] == {"order_id": "A12345"}
    assert "refund_id" not in out["tool_calls"][0]["arguments"]


def test_llm_no_tool_when_null() -> None:
    payload = {"tool_name": "null", "argument_keys": [], "reason": "闲聊"}
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        out = plan_tools(_llm_state("你好呀", {}))
    assert out["tool_status"] == "not_needed"
    assert out["tool_calls"] == []


def test_llm_unknown_tool_falls_back_to_rules() -> None:
    payload = {"tool_name": "delete_database", "argument_keys": [], "reason": ""}
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway", lambda: _fake_gateway(payload)
    ):
        out = plan_tools(_llm_state("查物流", {"order_id": "A12345"}, scenario="order_tracking"))
    assert out["tool_calls"][0]["tool_name"] == "query_logistics"  # rule fallback


def test_llm_gateway_error_falls_back_to_rules() -> None:
    def _raise(*a, **k):
        raise OSError("backend down")

    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway",
        lambda: SimpleNamespace(generate=_raise),
    ):
        out = plan_tools(_llm_state("查物流", {"order_id": "A12345"}, scenario="order_tracking"))
    assert out["tool_calls"][0]["tool_name"] == "query_logistics"


def test_llm_malformed_json_falls_back_to_rules() -> None:
    with patch.object(settings, "agent_tool_planner_llm_enabled", True), patch(
        "app.services.agents.tool_planner.get_model_gateway",
        lambda: _fake_gateway("not json at all"),
    ):
        out = plan_tools(_llm_state("查物流", {"order_id": "A12345"}, scenario="order_tracking"))
    assert out["tool_calls"][0]["tool_name"] == "query_logistics"
