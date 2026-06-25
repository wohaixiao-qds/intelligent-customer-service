from __future__ import annotations

from app.policies.rules import GUARDRAIL_RULES
from app.prompts import render_prompt
from app.services.agents.handoff import build_handoff_payload
from app.services.agents.state import AgentState
from app.services.confidence import classify_confidence


def apply_guardrail(state: AgentState) -> AgentState:
    request = state["request"]
    risk_tags: list[str] = []
    answer = state["answer"]
    action = state["action"]
    confidence = state["confidence"]
    confidence_level = str(state.get("confidence_level") or classify_confidence(confidence))
    risk_level = "low"
    tool_results = list(state.get("tool_results") or [])
    tool_success = any(result.get("status") == "success" for result in tool_results)

    for rule in GUARDRAIL_RULES:
        if any(keyword in request.message for keyword in rule["keywords"]):
            risk_tags.append(str(rule["tag"]))
            answer = render_prompt(
                str(rule["answer_template"]),
                selector=str(request.session_id) if request.session_id is not None else None,
            )
            action = str(rule["forced_action"])
            confidence = min(confidence, float(rule["max_confidence"]))
            confidence_level = classify_confidence(confidence)
            risk_level = str(rule["risk_level"])
            break

    if not state.get("retrieval_hits") and not tool_success:
        risk_tags.append("insufficient_knowledge")
        if risk_level != "high":
            risk_level = "medium"

    handoff_reason = state.get("handoff_reason")
    handoff_payload = state.get("handoff_payload")
    if action == "handoff":
        merged_state: AgentState = {
            **state,
            "answer": answer,
            "action": action,
            "confidence": confidence,
            "confidence_level": confidence_level,
            "risk_level": risk_level,
            "risk_tags": risk_tags,
        }
        payload = build_handoff_payload(merged_state)
        handoff_reason = payload.handoff_reason
        handoff_payload = payload

    return {
        "answer": answer,
        "action": action,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "risk_level": risk_level,
        "risk_tags": risk_tags,
        "handoff_reason": handoff_reason,
        "handoff_payload": handoff_payload,
    }
