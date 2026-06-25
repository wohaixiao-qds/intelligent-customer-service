from __future__ import annotations

from app.services.agents.state import AgentState
from app.services.agents.topic_signals import (
    detect_hit_topics,
    detect_query_topics,
    scenario_primary_topic,
)


def check_answer_alignment(state: AgentState) -> AgentState:
    hits = list(state.get("retrieval_hits") or [])
    if not hits:
        return {
            "answer_alignment": "not_applicable",
            "answer_conflict_reason": None,
            "topic_signals": {"query_topics": [], "hit_topics": []},
        }

    query = str(state.get("normalized_query") or state["request"].message)
    resolved_facts = dict(state.get("resolved_facts") or {})
    scenario = str(state.get("scenario") or "unknown_qa")
    query_topics = detect_query_topics(query, resolved_facts=resolved_facts)
    if not query_topics:
        scenario_topic = scenario_primary_topic(scenario)
        if scenario_topic is not None:
            query_topics = [scenario_topic]

    top_hit = hits[0]
    hit_topics = detect_hit_topics(top_hit.title, top_hit.content, top_hit.category)

    if not query_topics:
        return {
            "answer_alignment": "aligned",
            "answer_conflict_reason": None,
            "topic_signals": {"query_topics": [], "hit_topics": hit_topics},
        }

    overlap = set(query_topics) & set(hit_topics)
    if overlap:
        return {
            "answer_alignment": "aligned",
            "answer_conflict_reason": None,
            "topic_signals": {"query_topics": query_topics, "hit_topics": hit_topics},
        }

    if not hit_topics:
        reason = "当前证据主题不够明确，建议先澄清。"
        return {
            "answer_alignment": "weak",
            "answer_conflict_reason": reason,
            "topic_signals": {"query_topics": query_topics, "hit_topics": hit_topics},
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "weak_answer_alignment",
            "evidence_status": "insufficient",
            "decision_reason": reason,
        }

    reason = "当前命中的知识主题与用户问题不一致，避免直接回答。"
    return {
        "answer_alignment": "off_topic",
        "answer_conflict_reason": reason,
        "topic_signals": {"query_topics": query_topics, "hit_topics": hit_topics},
        "next_action": "clarify",
        "response_mode": "direct_response",
        "clarify_reason_code": "off_topic_answer",
        "evidence_status": "insufficient",
        "decision_reason": reason,
    }
