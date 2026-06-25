from __future__ import annotations

import json
from typing import cast

from app.core.config import settings
from app.prompts import render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway
from app.services.query_rewrite import IntentType, align_intent_with_scenario, detect_confidence

_ALLOWED_SCENARIOS = {
    "campaign_qa",
    "policy_qa",
    "product_qa",
    "sop_qa",
    "order_tracking",
    "account_order_list_lookup",
    "refund_progress",
    "after_sales_apply",
    "complaint_escalation",
    "unknown_qa",
}


def route_with_llm(
    state: AgentState,
    *,
    intent: IntentType,
    scenario: str,
    category_hint: str | None,
) -> dict[str, object] | None:
    if not settings.llm_router_enabled:
        return None

    request = state["request"]
    recent_messages = json.dumps(list(state.get("recent_messages") or []), ensure_ascii=False)
    resolved_facts = json.dumps(dict(state.get("resolved_facts") or {}), ensure_ascii=False)
    prompt = render_prompt(
        "router_llm",
        message=request.message,
        normalized_query=state.get("normalized_query") or request.message,
        recent_messages=recent_messages,
        resolved_facts=resolved_facts,
        current_intent=intent,
        current_scenario=scenario,
        current_category_hint=category_hint or "",
        allowed_scenarios=", ".join(sorted(_ALLOWED_SCENARIOS)),
    )
    response = get_model_gateway().generate(
        LLMRequest(
            task="router",
            messages=[
                LLMMessage(role="system", content=prompt),
                LLMMessage(role="user", content=request.message),
            ],
            response_format="json",
            metadata={"component": "router_llm"},
        )
    )
    payload = _parse_payload(response.output_text)
    if payload is None:
        return None

    llm_intent = _normalize_intent(str(payload.get("intent") or intent))
    llm_scenario = _normalize_scenario(str(payload.get("scenario") or scenario))
    if llm_scenario not in _ALLOWED_SCENARIOS:
        llm_scenario = scenario

    llm_category_hint = _normalize_category_hint(payload.get("category_hint"), llm_intent)
    llm_intent, llm_category_hint = align_intent_with_scenario(
        llm_intent,
        llm_category_hint,
        llm_scenario,
    )
    confidence = _normalize_confidence(
        payload.get("confidence"),
        fallback=detect_confidence(llm_intent, llm_scenario),
    )
    return {
        "intent": llm_intent,
        "scenario": llm_scenario,
        "category_hint": llm_category_hint,
        "intent_confidence": confidence,
        "decision_reason": str(payload.get("reason") or f"LLM 路由建议为 {llm_scenario}。"),
    }


def _parse_payload(output_text: str) -> dict[str, object] | None:
    try:
        payload = json.loads(output_text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize_intent(value: str) -> IntentType:
    if value in {"product", "policy", "campaign", "sop", "transaction", "unknown"}:
        return cast(IntentType, value)
    return "unknown"


def _normalize_scenario(value: str) -> str:
    return value.strip() or "unknown_qa"


def _normalize_category_hint(value: object, intent: IntentType) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if intent in {"product", "policy", "campaign", "sop"}:
        return intent
    return None


def _normalize_confidence(value: object, *, fallback: float) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return fallback
    if confidence < 0:
        return fallback
    return min(1.0, confidence)
