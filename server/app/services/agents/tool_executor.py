from __future__ import annotations

from app.policies.rules import RUNTIME_POLICY
from app.services.agents.state import AgentState
from app.services.tools import execute_tool_calls


def run_tools(state: AgentState) -> AgentState:
    tool_calls = list(state.get("tool_calls") or [])
    if not tool_calls:
        return {
            "tool_results": [],
            "tool_status": "not_needed",
        }

    results = execute_tool_calls(
        tool_calls,
        default_timeout_ms=int(RUNTIME_POLICY.get("default_tool_timeout_ms", 3000)),
        default_max_retries=int(RUNTIME_POLICY.get("default_tool_max_retries", 1)),
    )
    tool_status = _resolve_tool_status(results)

    return {
        "tool_results": results,
        "tool_status": tool_status,
    }


def _resolve_tool_status(results: list[dict[str, object]]) -> str:
    if results and all(result.get("status") == "success" for result in results):
        return "success"
    if results and all(result.get("status") == "empty" for result in results):
        return "empty"
    if any(result.get("status") == "timeout" for result in results):
        return "tool_timeout"
    if any(result.get("status") == "failed" for result in results):
        return "tool_failed"
    return "tool_failed"
