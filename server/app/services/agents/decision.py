from __future__ import annotations

from app.policies.rules import (
    DEFAULT_DECISION_POLICY,
    KNOWLEDGE_DECISION_POLICY,
    RUNTIME_POLICY,
    SCENARIO_POLICIES,
)
from app.services.agents.state import AgentState

_KNOWLEDGE_SCENARIOS = {"campaign_qa", "policy_qa", "product_qa", "sop_qa"}
_KNOWLEDGE_QUESTION_CUES = (
    "怎么",
    "怎么算",
    "规则",
    "是否",
    "可以",
    "能不能",
    "支持",
    "多久",
    "还能",
    "会不会",
    "是什么",
    "说明",
    "吗",
    "?",
    "？",
)
_ACTION_REQUEST_CUES = (
    "帮我",
    "给我",
    "申请",
    "取消",
    "修改",
    "开个",
    "开一张",
    "补开",
    "处理",
    "查一下",
    "查下",
    "看一下",
    "看下",
    "查询",
)


def make_decision(state: AgentState) -> AgentState:
    scenario = state.get("scenario", "unknown_qa")
    resolved_facts = dict(state.get("resolved_facts") or {})
    route_status = str(state.get("route_status") or "valid")
    route_conflict_reason = str(state.get("route_conflict_reason") or "").strip()
    route_signals = dict(state.get("route_signals") or {})
    intent = str(state.get("intent") or "unknown")
    message = str(state.get("normalized_query") or state["request"].message)
    tool_results = list(state.get("tool_results") or [])
    tool_status = _normalize_tool_status(str(state.get("tool_status", "not_needed")))
    loop_count = int(state.get("loop_count", 0)) + 1
    scenario_policy = SCENARIO_POLICIES.get(scenario, {})
    runtime_fallbacks = dict(RUNTIME_POLICY.get("fallback_actions") or {})

    if loop_count > int(RUNTIME_POLICY.get("max_agent_loop_count", 3)):
        return _build_fallback_decision("loop_exceeded", loop_count)

    if scenario == "memory_recall":
        return {
            "next_action": "reply",
            "response_mode": "direct_response",
            "decision_reason": "当前问题属于会话内已确认信息回查，直接走连续性回复。",
            "loop_count": loop_count,
        }

    if scenario_policy.get("force_action") == "handoff":
        return {
            "next_action": "handoff",
            "response_mode": str(scenario_policy.get("response_mode") or "direct_response"),
            "decision_reason": str(scenario_policy.get("reason") or "当前场景需转人工处理。"),
            "loop_count": loop_count,
        }

    unsupported_capability = str(route_signals.get("unsupported_capability") or "").strip()
    if unsupported_capability:
        return {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "unsupported_capability",
            "decision_reason": "当前诉求超出已接入工具能力，先向用户说明能力边界并澄清。",
            "loop_count": loop_count,
        }

    if route_status == "ambiguous":
        return {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "route_ambiguous",
            "decision_reason": route_conflict_reason or "当前问题存在多种可能场景，建议先澄清。",
            "loop_count": loop_count,
        }

    if route_status == "inconsistent":
        return {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "route_inconsistent",
            "decision_reason": route_conflict_reason or "当前路由与问题主题不一致，建议先澄清。",
            "loop_count": loop_count,
        }

    answerability_guard = _build_answerability_guard(
        message,
        intent=intent,
        scenario=scenario,
        route_signals=route_signals,
    )
    if answerability_guard is not None:
        return {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": answerability_guard["code"],
            "decision_reason": answerability_guard["reason"],
            "loop_count": loop_count,
        }

    tool_outcomes = scenario_policy.get("tool_outcomes") or {}
    if tool_results and tool_status in tool_outcomes:
        outcome = tool_outcomes[tool_status]
        return {
            "next_action": outcome["next_action"],
            "response_mode": outcome["response_mode"],
            "missing_slots": list(outcome.get("missing_slots") or []),
            "decision_reason": outcome["reason"],
            "loop_count": loop_count,
        }

    tool_fallback = _resolve_tool_fallback(tool_results, tool_status)
    if tool_fallback is not None:
        return {
            "next_action": tool_fallback["next_action"],
            "response_mode": tool_fallback["response_mode"],
            "decision_reason": tool_fallback["reason"],
            "loop_count": loop_count,
        }

    if tool_results and tool_status == "empty" and "tool_empty" in runtime_fallbacks:
        return _build_fallback_decision("tool_empty", loop_count)

    if tool_results and tool_status in runtime_fallbacks:
        return _build_fallback_decision(tool_status, loop_count)

    if scenario_policy:
        if not _slots_satisfied(resolved_facts, scenario_policy):
            return {
                "next_action": "clarify",
                "response_mode": "direct_response",
                "missing_slots": _resolve_missing_slots(resolved_facts, scenario_policy),
                "clarify_reason_code": "missing_slots",
                "decision_reason": str(
                    scenario_policy.get("clarify_reason") or "当前场景缺少必要信息。"
                ),
                "loop_count": loop_count,
            }

        if scenario == "after_sales_apply":
            return {
                "next_action": "reply",
                "response_mode": "direct_response",
                "decision_reason": "已收齐售后申请所需的最小信息，当前版本先明确提交能力边界。",
                "clarify_reason_code": "after_sales_apply_intake_ready",
                "loop_count": loop_count,
            }

        if scenario_policy.get("tool_enabled"):
            return {
                "next_action": "tool",
                "response_mode": "tool",
                "decision_reason": str(
                    scenario_policy.get("tool_reason") or "当前场景需要调用工具。"
                ),
                "loop_count": loop_count,
            }

    if scenario in _KNOWLEDGE_SCENARIOS:
        return {
            "next_action": KNOWLEDGE_DECISION_POLICY["next_action"],
            "response_mode": KNOWLEDGE_DECISION_POLICY["response_mode"],
            "decision_reason": KNOWLEDGE_DECISION_POLICY["reason"],
            "loop_count": loop_count,
        }

    return {
        "next_action": DEFAULT_DECISION_POLICY["next_action"],
        "response_mode": DEFAULT_DECISION_POLICY["response_mode"],
        "decision_reason": DEFAULT_DECISION_POLICY["reason"],
        "loop_count": loop_count,
    }


def _slots_satisfied(resolved_facts: dict[str, object], policy: dict[str, object]) -> bool:
    any_slots = tuple(policy.get("required_any_slots") or ())
    if any_slots and not any(bool(resolved_facts.get(key)) for key in any_slots):
        return False

    all_slots = tuple(policy.get("required_all_slots") or ())
    if all_slots and not all(bool(resolved_facts.get(key)) for key in all_slots):
        return False

    return True


def _resolve_missing_slots(
    resolved_facts: dict[str, object],
    policy: dict[str, object],
) -> list[str]:
    any_slots = tuple(policy.get("required_any_slots") or ())
    if any_slots and not any(bool(resolved_facts.get(key)) for key in any_slots):
        fallback = list(policy.get("clarify_missing_slots") or [])
        return fallback or list(any_slots)

    all_slots = tuple(policy.get("required_all_slots") or ())
    if all_slots:
        missing_all = [slot for slot in all_slots if not bool(resolved_facts.get(slot))]
        if missing_all:
            return missing_all

    return list(policy.get("clarify_missing_slots") or [])


def _build_fallback_decision(reason_key: str, loop_count: int) -> AgentState:
    fallback = dict(RUNTIME_POLICY.get("fallback_actions", {}).get(reason_key) or {})
    return {
        "next_action": str(fallback.get("next_action") or "handoff"),
        "response_mode": str(fallback.get("response_mode") or "direct_response"),
        "decision_reason": str(fallback.get("reason") or "进入兜底处理流程。"),
        "loop_count": loop_count,
    }


def _normalize_tool_status(tool_status: str) -> str:
    if tool_status == "failed":
        return "tool_failed"
    return tool_status


def _resolve_tool_fallback(
    tool_results: list[dict[str, object]],
    tool_status: str,
) -> dict[str, str] | None:
    if tool_status not in {"tool_timeout", "tool_failed"}:
        return None

    fallback_actions = [
        str(item.get("fallback_action") or "").strip()
        for item in tool_results
        if isinstance(item, dict)
    ]
    fallback_actions = [item for item in fallback_actions if item]
    if not fallback_actions:
        return None

    fallback_action = fallback_actions[0]
    if fallback_action == "clarify":
        if tool_status == "tool_timeout":
            reason = "售后工具调用超时，先向用户补充说明并收集更多信息。"
        else:
            reason = "售后工具调用失败，先向用户补充说明并收集更多信息。"
        return {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "reason": reason,
        }

    if fallback_action == "reply":
        if tool_status == "tool_timeout":
            reason = "售后工具调用超时，当前先按能力边界直接回复。"
        else:
            reason = "售后工具调用失败，当前先按能力边界直接回复。"
        return {
            "next_action": "reply",
            "response_mode": "direct_response",
            "reason": reason,
        }

    if tool_status == "tool_timeout":
        reason = "售后工具调用超时，转人工继续处理。"
    else:
        reason = "售后工具调用失败，转人工继续处理。"
    return {
        "next_action": "handoff",
        "response_mode": "direct_response",
        "reason": reason,
    }


def _build_answerability_guard(
    message: str,
    *,
    intent: str,
    scenario: str,
    route_signals: dict[str, object],
) -> dict[str, str] | None:
    if scenario not in _KNOWLEDGE_SCENARIOS:
        return None

    has_question_cue = any(cue in message for cue in _KNOWLEDGE_QUESTION_CUES)
    has_action_request = any(cue in message for cue in _ACTION_REQUEST_CUES)
    detected_topics = [
        str(item) for item in list(route_signals.get("detected_topics") or []) if isinstance(item, str)
    ]

    if has_action_request and not has_question_cue:
        return {
            "code": "answerability_guard",
            "reason": "当前问题更像执行或处理请求，未满足直接知识回答条件，优先澄清诉求。",
        }

    if scenario == "campaign_qa" and "order" in detected_topics and not has_question_cue:
        return {
            "code": "answerability_guard",
            "reason": "当前问题同时涉及活动与订单处理，未满足直接知识回答条件，优先澄清诉求。",
        }

    if scenario == "policy_qa" and "refund" in detected_topics and not has_question_cue:
        return {
            "code": "answerability_guard",
            "reason": "当前问题更像退款处理请求，未满足直接知识回答条件，优先澄清诉求。",
        }

    if intent == "unknown":
        return {
            "code": "answerability_guard",
            "reason": "当前问题未形成稳定知识问答意图，优先澄清诉求。",
        }

    return None
