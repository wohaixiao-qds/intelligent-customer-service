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
    resolved_facts = dict(state.get("resolved_facts") or {})
    detected_topics = detect_query_topics(message, resolved_facts=resolved_facts)
    expected_topic = scenario_primary_topic(scenario)
    unsupported_capability = detect_capability_gap(message, detected_topics)
    multi_intent_reason = detect_multi_intent_query(message)

    route_status = "valid"
    route_conflict_reason: str | None = None

    if multi_intent_reason:
        route_status = "ambiguous"
        route_conflict_reason = multi_intent_reason
    elif len(detected_topics) > 1 and not _is_compatible_topic_mix(expected_topic, detected_topics):
        route_status = "ambiguous"
        route_conflict_reason = "当前问题同时命中多个业务主题，建议优先澄清。"
    elif expected_topic is None and len(detected_topics) == 1:
        route_status = "inconsistent"
        route_conflict_reason = f"当前问题更像 {detected_topics[0]} 场景，但路由未给出明确场景。"
    elif expected_topic is not None and detected_topics and expected_topic not in detected_topics:
        route_status = "inconsistent"
        route_conflict_reason = (
            f"当前问题命中 {detected_topics[0]} 主题，但当前路由落在 {scenario}。"
        )

    return {
        "route_status": route_status,
        "route_conflict_reason": route_conflict_reason,
        "should_reset_context": bool(
            route_status == "inconsistent" and persisted_state.get("scenario")
        ),
        "route_signals": {
            "detected_topics": detected_topics,
            "expected_topic": expected_topic,
            "unsupported_capability": unsupported_capability,
            "multi_intent": bool(multi_intent_reason),
        },
    }


def _is_compatible_topic_mix(expected_topic: str | None, detected_topics: list[str]) -> bool:
    if expected_topic is None:
        return False

    if expected_topic not in detected_topics:
        return False

    allowed_companions = {
        "campaign": {"refund", "policy"},
        "refund": {"campaign", "policy"},
        "policy": {"campaign", "refund", "after_sales"},
        "after_sales": {"policy"},
        "product": {"after_sales", "policy"},
    }
    allowed_topics = {expected_topic, *(allowed_companions.get(expected_topic) or set())}
    return set(detected_topics).issubset(allowed_topics)
