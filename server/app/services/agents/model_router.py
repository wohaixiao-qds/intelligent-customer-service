from __future__ import annotations

from app.policies.model_policy import MODEL_COST_POLICY, MODEL_ROUTE_POLICIES
from app.services.agents.state import AgentState

_TIER_FALLBACK_ORDER = ("premium", "balanced", "economy")


def select_model_route(state: AgentState) -> dict[str, object]:
    requested_tier = _requested_tier(state)
    budget_limit = _budget_limit(state)
    prompt_tokens = _estimate_prompt_tokens(state)
    tier = requested_tier
    route = _build_route(tier, prompt_tokens, budget_limit)
    budget_action = "allow"

    while route["estimated_cost_usd"] > budget_limit and tier != "economy":
        tier = _degrade_tier(tier)
        route = _build_route(tier, prompt_tokens, budget_limit)
        budget_action = "downgraded"

    if route["estimated_cost_usd"] > budget_limit and tier == "economy":
        budget_action = "budget_exceeded"

    return {
        **route,
        "requested_tier": requested_tier,
        "budget_action": budget_action,
        "route_reason": _route_reason(state, requested_tier, tier),
    }


def _requested_tier(state: AgentState) -> str:
    scenario = str(state.get("scenario") or "")
    next_action = str(state.get("next_action") or "")
    if scenario in set(MODEL_COST_POLICY["premium_scenarios"]):
        return "premium"
    if next_action == "handoff":
        return "premium"
    if next_action == "clarify":
        return "economy"
    if next_action == "tool":
        return "economy"
    if float(state.get("retrieval_confidence") or 0.0) >= 0.8:
        return "economy"
    return "balanced"


def _budget_limit(state: AgentState) -> float:
    scenario = str(state.get("scenario") or "")
    if scenario in set(MODEL_COST_POLICY["premium_scenarios"]):
        return float(MODEL_COST_POLICY["high_risk_budget_usd"])
    return float(MODEL_COST_POLICY["default_budget_usd"])


def _estimate_prompt_tokens(state: AgentState) -> int:
    request = state["request"]
    recent_messages = list(state.get("recent_messages") or [])
    retrieval_hits = list(state.get("retrieval_hits") or [])
    text_length = len(request.message)
    text_length += sum(len(str(item.get("content") or "")) for item in recent_messages)
    text_length += sum(len(hit.content) for hit in retrieval_hits[:2])
    return max(80, int(text_length / 4))


def _build_route(tier: str, prompt_tokens: int, budget_limit: float) -> dict[str, object]:
    policy = MODEL_ROUTE_POLICIES[tier]
    estimated_cost = round(
        (prompt_tokens / 1000) * float(policy["cost_per_1k_tokens_usd"]),
        6,
    )
    return {
        "tier": tier,
        "provider": str(policy["provider"]),
        "model": str(policy["model"]),
        "estimated_prompt_tokens": prompt_tokens,
        "estimated_cost_usd": estimated_cost,
        "budget_limit_usd": budget_limit,
        "max_output_tokens": int(policy["max_output_tokens"]),
    }


def _degrade_tier(tier: str) -> str:
    index = _TIER_FALLBACK_ORDER.index(tier)
    return _TIER_FALLBACK_ORDER[min(index + 1, len(_TIER_FALLBACK_ORDER) - 1)]


def _route_reason(state: AgentState, requested_tier: str, selected_tier: str) -> str:
    scenario = str(state.get("scenario") or "unknown_qa")
    if requested_tier != selected_tier:
        return f"{scenario} 场景触发预算控制，模型从 {requested_tier} 降级到 {selected_tier}。"
    return f"{scenario} 场景使用 {selected_tier} 模型档位。"
