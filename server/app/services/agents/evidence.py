from __future__ import annotations

from app.policies.rules import EVIDENCE_POLICY
from app.services.agents.state import AgentState
from app.services.confidence import classify_confidence


def judge_evidence(state: AgentState) -> AgentState:
    hits = list(state.get("retrieval_hits") or [])
    retrieval_confidence = float(state.get("retrieval_confidence") or 0.0)
    confidence_level = classify_confidence(retrieval_confidence)
    retrieval_trace = state.get("retrieval_trace") or {}
    has_conflict = _read_has_conflict(retrieval_trace, fallback=bool(state.get("has_conflict") or False))
    hit_count = _read_hit_count(retrieval_trace, fallback=len(hits))

    if not hits:
        return {
            "confidence_level": "low",
            "evidence_status": "insufficient",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "decision_reason": EVIDENCE_POLICY["no_hit_reason"],
        }

    if confidence_level == "low":
        return {
            "confidence_level": confidence_level,
            "evidence_status": "insufficient",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "decision_reason": EVIDENCE_POLICY["low_confidence_reason"],
        }

    if has_conflict:
        return {
            "confidence_level": confidence_level,
            "evidence_status": "insufficient",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "decision_reason": EVIDENCE_POLICY["conflict_reason"],
        }

    if confidence_level == "medium" and hit_count < 2:
        return {
            "confidence_level": confidence_level,
            "evidence_status": "insufficient",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "decision_reason": EVIDENCE_POLICY["single_hit_reason"],
        }

    return {
        "confidence_level": confidence_level,
        "evidence_status": "sufficient",
        "decision_reason": state.get("decision_reason", "证据充分，进入回答。"),
    }


def _read_has_conflict(trace: object, *, fallback: bool) -> bool:
    if isinstance(trace, dict):
        return bool(trace.get("has_conflict", fallback))
    return bool(getattr(trace, "has_conflict", fallback))


def _read_hit_count(trace: object, *, fallback: int) -> int:
    if isinstance(trace, dict):
        return int(trace.get("hit_count", fallback))
    return int(getattr(trace, "hit_count", fallback))
