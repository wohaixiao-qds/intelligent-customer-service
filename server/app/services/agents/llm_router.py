from __future__ import annotations

import json
from typing import cast

from app.core.config import settings
from app.policies.rules import ROUTER_POLICY
from app.prompts import get_prompt_trace, prompt_selector_from_state, render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMProviderError, LLMRequest, get_model_gateway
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
    "after_sales_progress",
    "complaint_escalation",
    "unknown_qa",
}

_SUBROUTER_CONFIG: dict[str, dict[str, object]] = {
    "after_sales": {
        "prompt_name": "after_sales_router_llm",
        "metadata_component": "after_sales_router_llm",
    },
    "transaction": {
        "prompt_name": "transaction_router_llm",
        "metadata_component": "transaction_router_llm",
    },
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

    route_policy = _resolve_route_policy(
        scenario=scenario,
        category_hint=category_hint,
    )
    gateway = get_model_gateway()
    recent_messages = json.dumps(list(state.get("recent_messages") or []), ensure_ascii=False)
    resolved_facts = json.dumps(dict(state.get("resolved_facts") or {}), ensure_ascii=False)

    domain_route = _run_router_prompt(
        prompt_name="domain_router_llm",
        gateway=gateway,
        state=state,
        recent_messages=recent_messages,
        resolved_facts=resolved_facts,
        current_intent=intent,
        current_scenario=scenario,
        current_category_hint=category_hint,
        metadata_component="domain_router_llm",
        route_policy=route_policy,
    )
    if domain_route is None:
        return None
    if domain_route.get("route_source") != "llm_primary":
        return domain_route

    domain_intent = cast(IntentType, domain_route["intent"])
    domain_scenario = str(domain_route["scenario"])
    domain_category_hint = (
        domain_route["category_hint"] if isinstance(domain_route.get("category_hint"), str) else None
    )

    subrouter_config = _resolve_subrouter_config(
        scenario=domain_scenario,
        category_hint=domain_category_hint,
        route_policy=route_policy,
    )
    if subrouter_config is not None:
        sub_route = _run_router_prompt(
            prompt_name=str(subrouter_config["prompt_name"]),
            gateway=gateway,
            state=state,
            recent_messages=recent_messages,
            resolved_facts=resolved_facts,
            current_intent=domain_intent,
            current_scenario=domain_scenario,
            current_category_hint=domain_category_hint,
            metadata_component=str(subrouter_config["metadata_component"]),
            route_policy=route_policy,
        )
        if sub_route is None:
            return None
        if sub_route.get("route_source") != "llm_primary":
            recovery_reason = sub_route.get("recovery_reason")
            if recovery_reason is not None:
                sub_route["recovery_reason"] = f"{subrouter_config['metadata_component']}:{recovery_reason}"
            return sub_route

        sub_route["route_stage"] = f"domain_then_{subrouter_config['metadata_component']}"
        return sub_route

    domain_route["route_stage"] = "domain_only"
    return domain_route


def _run_router_prompt(
    *,
    prompt_name: str,
    gateway,
    state: AgentState,
    recent_messages: str,
    resolved_facts: str,
    current_intent: IntentType,
    current_scenario: str,
    current_category_hint: str | None,
    metadata_component: str,
    route_policy: dict[str, object],
    compact_mode: bool = False,
    allow_compact_retry: bool = True,
) -> dict[str, object] | None:
    request = state["request"]
    selector = prompt_selector_from_state(state)
    prompt = render_prompt(
        prompt_name,
        selector=selector,
        compact_mode="yes" if compact_mode else "no",
        message=request.message,
        normalized_query=state.get("normalized_query") or request.message,
        recent_messages=recent_messages,
        resolved_facts=resolved_facts,
        current_intent=current_intent,
        current_scenario=current_scenario,
        current_category_hint=current_category_hint or "",
        allowed_scenarios=", ".join(sorted(_ALLOWED_SCENARIOS)),
    )
    try:
        response = gateway.generate(
            LLMRequest(
                task="router",
                messages=[
                    LLMMessage(role="system", content=prompt),
                    LLMMessage(role="user", content=request.message),
                ],
                response_format="json",
                metadata={"component": metadata_component},
            )
        )
    except LLMProviderError as error:
        retried = _retry_with_compact_prompt(
            failure_type="provider_error",
            failure_reason=f"llm_provider_error: {error}",
            prompt_name=prompt_name,
            gateway=gateway,
            state=state,
            recent_messages=recent_messages,
            resolved_facts=resolved_facts,
            current_intent=current_intent,
            current_scenario=current_scenario,
            current_category_hint=current_category_hint,
            metadata_component=metadata_component,
            route_policy=route_policy,
            allow_compact_retry=allow_compact_retry,
        )
        if retried is not None:
            return retried
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": f"llm_provider_error: {error}",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    payload = _parse_payload(response.output_text)
    if payload is None:
        retried = _retry_with_compact_prompt(
            failure_type="parse_error",
            failure_reason="llm_parse_error",
            prompt_name=prompt_name,
            gateway=gateway,
            state=state,
            recent_messages=recent_messages,
            resolved_facts=resolved_facts,
            current_intent=current_intent,
            current_scenario=current_scenario,
            current_category_hint=current_category_hint,
            metadata_component=metadata_component,
            route_policy=route_policy,
            allow_compact_retry=allow_compact_retry,
        )
        if retried is not None:
            return retried
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": "llm_parse_error",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    payload_error = _validate_payload_shape(payload)
    if payload_error is not None:
        retried = _retry_with_compact_prompt(
            failure_type="invalid_output",
            failure_reason=payload_error,
            prompt_name=prompt_name,
            gateway=gateway,
            state=state,
            recent_messages=recent_messages,
            resolved_facts=resolved_facts,
            current_intent=current_intent,
            current_scenario=current_scenario,
            current_category_hint=current_category_hint,
            metadata_component=metadata_component,
            route_policy=route_policy,
            allow_compact_retry=allow_compact_retry,
        )
        if retried is not None:
            return retried
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": payload_error,
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    llm_intent = _normalize_intent(str(payload.get("intent") or current_intent))
    llm_scenario = _normalize_scenario(str(payload.get("scenario") or current_scenario))
    if llm_scenario not in _ALLOWED_SCENARIOS:
        retried = _retry_with_compact_prompt(
            failure_type="invalid_output",
            failure_reason=f"invalid_scenario:{llm_scenario}",
            prompt_name=prompt_name,
            gateway=gateway,
            state=state,
            recent_messages=recent_messages,
            resolved_facts=resolved_facts,
            current_intent=current_intent,
            current_scenario=current_scenario,
            current_category_hint=current_category_hint,
            metadata_component=metadata_component,
            route_policy=route_policy,
            allow_compact_retry=allow_compact_retry,
        )
        if retried is not None:
            return retried
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": f"invalid_scenario:{llm_scenario}",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    llm_category_hint = _normalize_category_hint(payload.get("category_hint"), llm_intent)
    llm_intent, llm_category_hint = align_intent_with_scenario(
        llm_intent,
        llm_category_hint,
        llm_scenario,
    )
    is_multi_intent = _normalize_is_multi_intent(payload.get("is_multi_intent"))
    if llm_category_hint is None and llm_scenario in {
        "order_tracking",
        "account_order_list_lookup",
        "refund_progress",
    }:
        llm_category_hint = "transaction"
    confidence = _normalize_confidence(
        payload.get("confidence"),
        fallback=detect_confidence(llm_intent, llm_scenario),
    )
    validation = _validate_against_route_policy(
        route_policy,
        intent=llm_intent,
        scenario=llm_scenario,
        confidence=confidence,
        category_hint=llm_category_hint,
        allow_domain_pass_through=(
            prompt_name == "domain_router_llm" and llm_category_hint == "after_sales"
        ),
    )
    if validation is not None:
        return validation

    if is_multi_intent:
        return {
            "intent": llm_intent,
            "scenario": llm_scenario,
            "category_hint": llm_category_hint,
            "intent_confidence": confidence,
            "decision_reason": str(payload.get("reason") or "LLM 检测到多个并列诉求。"),
            "route_source": "llm_primary",
            "recovery_action": "clarify_ready",
            "recovery_reason": "multi_intent",
            "router_policy": route_policy,
            "route_status": "ambiguous",
            "route_conflict_reason": "LLM 检测到多个并列诉求，建议拆开处理或先确认优先级。",
            "recovery_path": ["llm_primary", "clarify_ready"],
            "prompt_versions": get_prompt_trace(),
        }

    return {
        "intent": llm_intent,
        "scenario": llm_scenario,
        "category_hint": llm_category_hint,
        "intent_confidence": confidence,
        "decision_reason": str(payload.get("reason") or f"LLM 路由建议为 {llm_scenario}。"),
        "route_source": "llm_primary",
        "recovery_action": None,
        "recovery_reason": None,
        "router_policy": route_policy,
        "recovery_path": ["llm_primary"] if not compact_mode else ["llm_primary", "retry_compact_prompt"],
        "prompt_versions": get_prompt_trace(),
    }


def _retry_with_compact_prompt(
    *,
    failure_type: str,
    failure_reason: str,
    prompt_name: str,
    gateway,
    state: AgentState,
    recent_messages: str,
    resolved_facts: str,
    current_intent: IntentType,
    current_scenario: str,
    current_category_hint: str | None,
    metadata_component: str,
    route_policy: dict[str, object],
    allow_compact_retry: bool,
) -> dict[str, object] | None:
    if not allow_compact_retry:
        return None

    recovery_action = _resolve_recovery_action(route_policy, failure_type)
    if recovery_action != "retry_compact_prompt":
        return None

    retried = _run_router_prompt(
        prompt_name=prompt_name,
        gateway=gateway,
        state=state,
        recent_messages=recent_messages,
        resolved_facts=resolved_facts,
        current_intent=current_intent,
        current_scenario=current_scenario,
        current_category_hint=current_category_hint,
        metadata_component=metadata_component,
        route_policy=route_policy,
        compact_mode=True,
        allow_compact_retry=False,
    )
    if retried is None:
        return None

    if retried.get("route_source") == "llm_primary":
        retried["recovery_action"] = recovery_action
        retried["recovery_reason"] = failure_reason
        retried["recovery_path"] = ["llm_primary", recovery_action]
        return retried

    retry_reason = str(retried.get("recovery_reason") or "").strip()
    retried["recovery_reason"] = _compose_recovery_reason(
        failure_reason,
        retry_reason,
    )
    retried["recovery_path"] = ["llm_primary", recovery_action, "fallback_rule"]
    return retried


def _resolve_subrouter_config(
    *,
    scenario: str,
    category_hint: str | None,
    route_policy: dict[str, object],
) -> dict[str, object] | None:
    if category_hint and category_hint in _SUBROUTER_CONFIG:
        return dict(_SUBROUTER_CONFIG[category_hint])
    if route_policy and route_policy.get("domain") in _SUBROUTER_CONFIG:
        return dict(_SUBROUTER_CONFIG[str(route_policy["domain"])])
    if scenario in {"order_tracking", "account_order_list_lookup", "refund_progress"}:
        return dict(_SUBROUTER_CONFIG["transaction"])
    return None


def _parse_payload(output_text: str) -> dict[str, object] | None:
    try:
        payload = json.loads(output_text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _validate_payload_shape(payload: dict[str, object]) -> str | None:
    required_fields = ("intent", "scenario", "category_hint", "confidence", "reason")
    missing_fields = [field for field in required_fields if field not in payload]
    if missing_fields:
        return f"invalid_output:missing_fields:{','.join(missing_fields)}"

    if not isinstance(payload.get("intent"), str) or not str(payload.get("intent") or "").strip():
        return "invalid_output:intent"
    if not isinstance(payload.get("scenario"), str) or not str(payload.get("scenario") or "").strip():
        return "invalid_output:scenario"
    if not isinstance(payload.get("category_hint"), str):
        return "invalid_output:category_hint"
    if not isinstance(payload.get("reason"), str) or not str(payload.get("reason") or "").strip():
        return "invalid_output:reason"
    if "is_multi_intent" in payload and not isinstance(payload.get("is_multi_intent"), bool):
        return "invalid_output:is_multi_intent"

    try:
        confidence = float(payload.get("confidence"))
    except (TypeError, ValueError):
        return "invalid_output:confidence"
    if confidence < 0 or confidence > 1:
        return "invalid_output:confidence_range"

    return None


def _normalize_intent(value: str) -> IntentType:
    if value in {"product", "policy", "campaign", "sop", "transaction", "unknown"}:
        return cast(IntentType, value)
    return "unknown"


def _normalize_scenario(value: str) -> str:
    return value.strip() or "unknown_qa"


def _normalize_category_hint(value: object, intent: IntentType) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if intent == "transaction":
        return "transaction"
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


def _normalize_is_multi_intent(value: object) -> bool:
    return bool(value) if isinstance(value, bool) else False


def _resolve_route_policy(*, scenario: str, category_hint: str | None) -> dict[str, object]:
    if category_hint == "transaction" or scenario in {
        "order_tracking",
        "account_order_list_lookup",
        "refund_progress",
    }:
        return dict(ROUTER_POLICY.get("transaction") or {})
    if category_hint == "after_sales" or scenario in {
        "after_sales_apply",
        "after_sales_progress",
        "complaint_escalation",
    }:
        return dict(ROUTER_POLICY.get("after_sales") or {})
    return {}


def _validate_against_route_policy(
    route_policy: dict[str, object],
    *,
    intent: IntentType,
    scenario: str,
    confidence: float,
    category_hint: str | None,
    allow_domain_pass_through: bool = False,
) -> dict[str, object] | None:
    if not route_policy:
        return None

    if allow_domain_pass_through and category_hint == "after_sales":
        return None

    allowed_scenarios = set(route_policy.get("allowed_scenarios") or [])
    if allowed_scenarios and scenario not in allowed_scenarios:
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": f"policy_blocked_scenario:{scenario}",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    allowed_intents = set(route_policy.get("allowed_intents") or [])
    if allowed_intents and intent not in allowed_intents:
        return {
            "route_source": "rule_fallback",
            "recovery_action": "fallback_rule",
            "recovery_reason": f"policy_blocked_intent:{intent}",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "fallback_rule"],
            "prompt_versions": get_prompt_trace(),
        }

    if category_hint is None and route_policy.get("default_category_hint"):
        category_hint = str(route_policy.get("default_category_hint"))

    low_confidence_threshold = float(route_policy.get("clarify_confidence_threshold") or 0.0)
    if low_confidence_threshold and confidence < low_confidence_threshold:
        return {
            "intent": intent,
            "scenario": scenario,
            "category_hint": category_hint,
            "intent_confidence": confidence,
            "decision_reason": f"LLM 已识别为 {scenario}，但置信度较低，后续应优先澄清。",
            "route_source": "llm_primary",
            "recovery_action": "clarify_ready",
            "recovery_reason": f"low_confidence:{confidence:.2f}",
            "router_policy": route_policy,
            "recovery_path": ["llm_primary", "clarify_ready"],
            "prompt_versions": get_prompt_trace(),
        }

    high_risk_scenarios = set(route_policy.get("high_risk_scenarios") or [])
    high_risk_min_confidence = float(route_policy.get("high_risk_min_confidence") or 0.0)
    if (
        high_risk_scenarios
        and scenario in high_risk_scenarios
        and high_risk_min_confidence
        and confidence < high_risk_min_confidence
    ):
        return {
            "intent": intent,
            "scenario": scenario,
            "category_hint": category_hint,
            "intent_confidence": confidence,
            "decision_reason": f"LLM 已识别到高风险场景 {scenario}，但当前置信度不足，后续应优先澄清或人工确认。",
            "route_source": "llm_primary",
            "recovery_action": "clarify_ready",
            "recovery_reason": f"high_risk_low_confidence:{confidence:.2f}",
            "router_policy": route_policy,
            "route_status": "ambiguous",
            "route_conflict_reason": f"高风险场景 {scenario} 置信度不足，建议先澄清。",
            "recovery_path": ["llm_primary", "clarify_ready"],
            "prompt_versions": get_prompt_trace(),
        }

    return None


def _resolve_recovery_action(route_policy: dict[str, object], failure_type: str) -> str | None:
    recovery_actions = dict(route_policy.get("recovery_actions") or {})
    raw_action = recovery_actions.get(failure_type)
    if raw_action is None:
        return None
    action = str(raw_action).strip()
    return action or None


def _compose_recovery_reason(primary_reason: str, retry_reason: str) -> str:
    if not retry_reason:
        return primary_reason
    return f"{primary_reason} -> {retry_reason}"
