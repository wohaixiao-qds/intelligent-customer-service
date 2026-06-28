import time

import pytest

from app.services.agents.tool_executor import run_tools
from app.services.tools import base


def test_tool_executor_returns_success_for_logistics_query() -> None:
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "query_logistics",
                    "arguments": {"order_id": "A123456"},
                }
            ]
        }
    )

    assert state["tool_status"] == "success"
    assert state["tool_results"][0]["tool_name"] == "query_logistics"


def test_tool_executor_returns_success_for_account_order_lookup() -> None:
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "query_account_orders",
                    "arguments": {"account_user_id": "user-123"},
                }
            ]
        }
    )

    assert state["tool_status"] == "success"
    assert state["tool_results"][0]["tool_name"] == "query_account_orders"
    assert state["tool_results"][0]["data"]["unsigned_count"] == 2


def test_tool_executor_returns_success_for_after_sales_progress_query() -> None:
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "query_after_sales_case",
                    "arguments": {"after_sales_case_id": "AS20260626001"},
                    "fallback_action": "handoff",
                }
            ]
        }
    )

    assert state["tool_status"] == "success"
    assert state["tool_results"][0]["tool_name"] == "query_after_sales_case"
    assert state["tool_results"][0]["data"]["case_status"] == "processing"
    assert state["tool_results"][0]["fallback_action"] == "handoff"


def test_tool_executor_returns_empty_when_lookup_keys_missing() -> None:
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "query_logistics",
                    "arguments": {},
                }
            ]
        }
    )

    assert state["tool_status"] == "empty"


def test_tool_executor_retries_failed_tool_once_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = {"count": 0}

    def flaky_tool(arguments: dict[str, object]) -> dict[str, object]:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return {
                "status": "failed",
                "data": {},
                "error_code": "temporary_error",
                "error_message": "temporary failure",
            }
        return {
            "status": "success",
            "data": {"order_id": str(arguments.get("order_id") or "")},
            "error_code": None,
            "error_message": None,
        }

    monkeypatch.setitem(base._TOOL_REGISTRY, "flaky_tool", flaky_tool)
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "flaky_tool",
                    "arguments": {"order_id": "A123456"},
                    "max_retries": 1,
                }
            ]
        }
    )

    assert state["tool_status"] == "success"
    assert state["tool_results"][0]["attempt_count"] == 2
    assert attempts["count"] == 2


def test_tool_executor_marks_timeout_when_tool_exceeds_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def slow_tool(arguments: dict[str, object]) -> dict[str, object]:
        time.sleep(0.02)
        return {
            "status": "success",
            "data": {"order_id": str(arguments.get("order_id") or "")},
            "error_code": None,
            "error_message": None,
        }

    monkeypatch.setitem(base._TOOL_REGISTRY, "slow_tool", slow_tool)
    state = run_tools(
        {
            "tool_calls": [
                {
                    "tool_name": "slow_tool",
                    "arguments": {"order_id": "A123456"},
                    "timeout_ms": 1,
                    "max_retries": 0,
                    "fallback_action": "handoff",
                }
            ]
        }
    )

    assert state["tool_status"] == "tool_timeout"
    assert state["tool_results"][0]["status"] == "timeout"
    assert state["tool_results"][0]["timeout_ms"] == 1
    assert state["tool_results"][0]["fallback_action"] == "handoff"
