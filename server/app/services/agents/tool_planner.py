from __future__ import annotations

from app.policies.tool_policy import build_tool_call
from app.services.agents.state import AgentState


def plan_tools(state: AgentState) -> AgentState:
    scenario = state.get("scenario", "unknown_qa")
    resolved_facts = dict(state.get("resolved_facts") or {})
    tool_calls: list[dict[str, object]] = []
    tool_call = build_tool_call(scenario, resolved_facts=resolved_facts)
    if tool_call is not None:
        tool_calls.append(tool_call)

    return {
        "tool_calls": tool_calls,
        "tool_status": "planned" if tool_calls else "not_needed",
    }
