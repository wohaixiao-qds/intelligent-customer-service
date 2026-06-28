from __future__ import annotations

from app.policies.rules import ANSWER_ALIGNMENT_SIMILARITY_THRESHOLD
from app.services.agents.state import AgentState
from app.services.agents.topic_signals import (
    detect_hit_topics,
    detect_query_topics,
    scenario_primary_topic,
)
from app.services.embedding import embed_text


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    """向量已 L2 归一化，点积即余弦。"""

    return sum(a * b for a, b in zip(left, right, strict=True))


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

    # 向量语义对齐优先：query 与 top_hit 内容余弦超过阈值即视为对齐，
    # 避免关键词主题表覆盖不全（如"充电器/登机箱/婴儿推车"）把正确命中误判成跑题。
    similarity = _cosine_similarity(embed_text(query), embed_text(top_hit.content))
    if similarity >= ANSWER_ALIGNMENT_SIMILARITY_THRESHOLD:
        return {
            "answer_alignment": "aligned",
            "answer_conflict_reason": None,
            "topic_signals": {
                "query_topics": query_topics,
                "hit_topics": hit_topics,
                "semantic_alignment": round(similarity, 4),
            },
        }

    overlap = set(query_topics) & set(hit_topics)
    if overlap:
        return {
            "answer_alignment": "aligned",
            "answer_conflict_reason": None,
            "topic_signals": {
                "query_topics": query_topics,
                "hit_topics": hit_topics,
                "semantic_alignment": round(similarity, 4),
            },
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
