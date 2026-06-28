from __future__ import annotations

from app.core.config import settings
from app.policies.tool_policy import TOOL_PLAN_POLICIES, build_tool_call
from app.prompts import prompt_selector_from_state, render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway
from app.services.skills.registry import get_skill
from app.services.tools.base import _TOOL_REGISTRY

# tool_name → {arg_fields, reason}; the catalog the LLM picks from. Built from
# the rule policies so the LLM catalog and the deterministic fallback stay in
# sync automatically.
_TOOL_CATALOG: dict[str, dict[str, object]] = {}
for _policy in TOOL_PLAN_POLICIES.values():
    _name = str(_policy["tool_name"])
    if _name in _TOOL_CATALOG:
        continue
    _TOOL_CATALOG[_name] = {
        "argument_fields": list(_policy["argument_fields"]),
        "reason": str(_policy["reason"]),
    }


def plan_tools(state: AgentState) -> AgentState:
    tool_calls = _plan_with_llm(state) if settings.agent_tool_planner_llm_enabled else None
    if tool_calls is None:
        # Rule-based fallback (also the default when the flag is off).
        tool_calls = _plan_with_rules(state)

    tool_calls = _enforce_skill_tools(state, tool_calls)
    return {
        "tool_calls": tool_calls,
        "tool_status": "planned" if tool_calls else "not_needed",
    }


def _plan_with_rules(state: AgentState) -> list[dict[str, object]]:
    scenario = state.get("scenario", "unknown_qa")
    tool_call = build_tool_call(scenario, resolved_facts=dict(state.get("resolved_facts") or {}))
    if tool_call is None:
        return []
    selected_skill = str(state.get("selected_skill") or "").strip()
    if selected_skill:
        tool_call["skill_name"] = selected_skill
    return [tool_call]


def _plan_with_llm(state: AgentState) -> list[dict[str, object]] | None:
    """LLM picks tool_name + which facts to pass; values stay deterministic.

    Returns ``None`` to signal "fall back to the rule planner" on any failure
    (flag mis-set, LLM error, invalid output). Never raises.
    """
    request = state["request"]
    message = str(state.get("normalized_query") or request.message)
    resolved_facts = {k: v for k, v in (state.get("resolved_facts") or {}).items() if v}
    catalog = _format_catalog()
    try:
        prompt = render_prompt(
            "tool_planner_llm",
            selector=prompt_selector_from_state(state),
            tool_catalog=catalog,
            known_facts=_format_facts(resolved_facts),
            message=message,
        )
        response = get_model_gateway().generate(
            LLMRequest(
                task="tool_planner",
                messages=[
                    LLMMessage(role="system", content=prompt),
                    LLMMessage(role="user", content=message),
                ],
                response_format="json",
                temperature=0.0,
                metadata={"component": "tool_planner"},
            ),
            model_route=None,
        )
        decision = _parse_tool_decision(response.output_text, resolved_facts)
    except Exception:
        return None
    if decision is None:
        return None
    if not decision:  # LLM chose no tool
        return []
    return decision


def _parse_tool_decision(
    output_text: str, resolved_facts: dict[str, object]
) -> list[dict[str, object]] | None | list:
    import json
    import re

    cleaned = re.sub(r"<think>.*?</think>", " ", output_text or "", flags=re.DOTALL)
    try:
        payload = json.loads(cleaned.strip())
    except (ValueError, TypeError):
        # try balanced {...} extraction
        start = cleaned.find("{")
        if start == -1:
            return None
        depth = 0
        for i in range(start, len(cleaned)):
            if cleaned[i] == "{":
                depth += 1
            elif cleaned[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        payload = json.loads(cleaned[start : i + 1])
                        break
                    except (ValueError, TypeError):
                        return None
        else:
            return None
    if not isinstance(payload, dict):
        return None

    tool_name = str(payload.get("tool_name") or "").strip()
    if not tool_name or tool_name == "null":
        return []  # explicit no-tool
    # Deterministic guard: tool must be registered.
    if tool_name not in _TOOL_REGISTRY:
        return None

    # Arguments come from resolved_facts (LLM only chooses the keys), so it can
    # never invent an order ID / refund ID / etc. Keys are further whitelisted
    # to the tool's declared argument_fields, so the LLM can't smuggle in a
    # field the tool doesn't accept.
    catalog_entry = _TOOL_CATALOG.get(tool_name) or {}
    allowed_fields = set(catalog_entry.get("argument_fields") or [])
    arg_keys = payload.get("argument_keys") or []
    arguments: dict[str, object] = {}
    if isinstance(arg_keys, list):
        for key in arg_keys:
            key = str(key)
            if key in resolved_facts and key in allowed_fields:
                arguments[key] = resolved_facts[key]

    timeout_ms = None
    max_retries = None
    fallback_action = None
    for policy in TOOL_PLAN_POLICIES.values():
        if str(policy["tool_name"]) == tool_name:
            timeout_ms = policy.get("timeout_ms")
            max_retries = policy.get("max_retries")
            fallback_action = policy.get("fallback_action")
            break

    call: dict[str, object] = {
        "tool_name": tool_name,
        "arguments": arguments,
        "reason": str(payload.get("reason") or catalog_entry.get("reason") or ""),
    }
    if timeout_ms is not None:
        call["timeout_ms"] = timeout_ms
    if max_retries is not None:
        call["max_retries"] = max_retries
    if fallback_action is not None:
        call["fallback_action"] = fallback_action
    return [call]


def _enforce_skill_tools(
    state: AgentState, tool_calls: list[dict[str, object]]
) -> list[dict[str, object]]:
    """If a skill is selected, drop any tool not in its allowed tool set."""
    selected_skill = str(state.get("selected_skill") or "").strip()
    if not selected_skill:
        return tool_calls
    skill = get_skill(selected_skill)
    if skill is None or not skill.tool_names:
        return tool_calls
    allowed = set(skill.tool_names)
    kept: list[dict[str, object]] = []
    for call in tool_calls:
        if str(call.get("tool_name") or "") in allowed:
            call["skill_name"] = selected_skill
            kept.append(call)
    return kept


def _format_catalog() -> str:
    lines = []
    for name, entry in _TOOL_CATALOG.items():
        fields = ", ".join(str(f) for f in (entry.get("argument_fields") or []))
        lines.append(f"- {name}（参数: {fields or '无'}）：{entry.get('reason')}")
    return "\n".join(lines)


def _format_facts(facts: dict[str, object]) -> str:
    if not facts:
        return "（无）"
    return "\n".join(f"- {k}: {v}" for k, v in facts.items())
