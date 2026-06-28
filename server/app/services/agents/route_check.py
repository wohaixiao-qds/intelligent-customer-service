from __future__ import annotations

from app.services.agents.state import AgentState
from app.services.agents.topic_signals import (
    detect_capability_gap,
    detect_multi_intent_query,
    detect_query_topics,
    scenario_primary_topic,
)


def check_route(state: AgentState) -> AgentState:
    message = str(state.get("normalized_query") or state["request"].message)
    scenario = str(state.get("scenario") or "unknown_qa")
    persisted_state = dict(state.get("persisted_state") or {})
    existing_route_status = str(state.get("route_status") or "").strip()
    existing_route_conflict_reason = str(state.get("route_conflict_reason") or "").strip() or None
    existing_route_signals = dict(state.get("route_signals") or {})
    resolved_facts = dict(state.get("resolved_facts") or {})
    detected_topics = detect_query_topics(message, resolved_facts=resolved_facts)
    if scenario == "memory_recall":
        return {
            "route_status": "valid",
            "route_conflict_reason": None,
            "should_reset_context": False,
            "route_signals": {
                **existing_route_signals,
                "detected_topics": detected_topics,
                "expected_topic": None,
                "unsupported_capability": None,
                "multi_intent": False,
            },
        }

    expected_topic = scenario_primary_topic(scenario)
    unsupported_capability = detect_capability_gap(message, detected_topics)
    multi_intent_reason = detect_multi_intent_query(message)
    route_status, route_conflict_reason = _resolve_route_status(
        existing_route_status=existing_route_status,
        existing_route_conflict_reason=existing_route_conflict_reason,
        expected_topic=expected_topic,
        detected_topics=detected_topics,
        multi_intent_reason=multi_intent_reason,
    )
    multi_intent = (
        bool(multi_intent_reason)
        or bool(existing_route_signals.get("multi_intent"))
        or _looks_like_multi_intent_conflict(route_conflict_reason)
    )

    return {
        "route_status": route_status,
        "route_conflict_reason": route_conflict_reason,
        "should_reset_context": bool(
            route_status == "inconsistent" and persisted_state.get("scenario")
        ),
        "route_signals": {
            **existing_route_signals,
            "detected_topics": detected_topics,
            "expected_topic": expected_topic,
            "unsupported_capability": unsupported_capability,
            "multi_intent": multi_intent,
        },
    }


def _resolve_route_status(
    *,
    existing_route_status: str,
    existing_route_conflict_reason: str | None,
    expected_topic: str | None,
    detected_topics: list[str],
    multi_intent_reason: str | None,
) -> tuple[str, str | None]:
    if existing_route_status in {"ambiguous", "inconsistent"}:
        if existing_route_conflict_reason:
            return existing_route_status, existing_route_conflict_reason
        return existing_route_status, _default_conflict_reason(
            route_status=existing_route_status,
            expected_topic=expected_topic,
            detected_topics=detected_topics,
            multi_intent_reason=multi_intent_reason,
        )

    return _local_route_judgement(
        expected_topic=expected_topic,
        detected_topics=detected_topics,
        multi_intent_reason=multi_intent_reason,
        default_status="valid",
    )


def _local_route_judgement(
    *,
    expected_topic: str | None,
    detected_topics: list[str],
    multi_intent_reason: str | None,
    default_status: str,
) -> tuple[str, str | None]:
    if multi_intent_reason:
        return "ambiguous", multi_intent_reason
    if len(detected_topics) > 1 and not _is_compatible_topic_mix(expected_topic, detected_topics):
        return "ambiguous", "当前问题同时命中多个业务主题，建议优先澄清。"
    if expected_topic is None and len(detected_topics) == 1:
        return "inconsistent", f"当前问题更像 {detected_topics[0]} 场景，但路由未给出明确场景。"
    if expected_topic is not None and detected_topics and expected_topic not in detected_topics:
        return "inconsistent", f"当前问题命中 {detected_topics[0]} 主题，但当前路由落在 {expected_topic} 主题场景。"
    return default_status, None


def _looks_like_multi_intent_conflict(route_conflict_reason: str | None) -> bool:
    if not route_conflict_reason:
        return False
    return "并列诉求" in route_conflict_reason


def _default_conflict_reason(
    *,
    route_status: str,
    expected_topic: str | None,
    detected_topics: list[str],
    multi_intent_reason: str | None,
) -> str:
    if route_status == "ambiguous":
        return multi_intent_reason or "当前问题存在多种可能场景，建议先澄清。"
    if expected_topic is None and len(detected_topics) == 1:
        return f"当前问题更像 {detected_topics[0]} 场景，但路由未给出明确场景。"
    if expected_topic is not None and detected_topics and expected_topic not in detected_topics:
        return f"当前问题命中 {detected_topics[0]} 主题，但当前路由与问题主题不一致。"
    return "当前路由与问题主题不一致，建议先澄清。"


def _is_compatible_topic_mix(expected_topic: str | None, detected_topics: list[str]) -> bool:
    if expected_topic is None:
        return False

    if expected_topic not in detected_topics:
        return False

    allowed_companions = {
        "campaign": {"refund", "policy"},
        "refund": {"campaign", "policy"},
        "policy": {"campaign", "refund", "after_sales", "product", "order"},
        "after_sales": {"policy", "product", "order", "complaint"},
        "complaint": {"after_sales", "policy"},
        "product": {"after_sales", "policy"},
    }
    allowed_topics = {expected_topic, *(allowed_companions.get(expected_topic) or set())}
    return set(detected_topics).issubset(allowed_topics)
