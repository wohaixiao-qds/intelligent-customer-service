from __future__ import annotations

from app.policies.rules import GUARDRAIL_RULES
from app.prompts import get_prompt_trace, prompt_selector_from_state, render_prompt
from app.services.agents.handoff import build_handoff_payload
from app.services.agents.state import AgentState
from app.services.confidence import classify_confidence

_AFTER_SALES_DISPUTE_KEYWORDS = ("不认可", "拒保", "争议", "复核", "复检")
_AFTER_SALES_DISPUTE_CONTEXT = ("质量问题", "检测结果", "检测", "保修", "售后", "维修")


def apply_guardrail(state: AgentState) -> AgentState:
    request = state["request"]
    selector = prompt_selector_from_state(state)
    risk_tags: list[str] = []
    answer = state["answer"]
    action = state["action"]
    confidence = state["confidence"]
    confidence_level = str(state.get("confidence_level") or classify_confidence(confidence))
    risk_level = "low"
    tool_results = list(state.get("tool_results") or [])
    tool_success = any(result.get("status") == "success" for result in tool_results)
    skill_metadata = dict(state.get("skill_metadata") or {})
    skill_guardrail = dict(skill_metadata.get("guardrail") or {})
    after_sales_handoff_prompt = str(
        skill_guardrail.get("handoff_prompt") or "guardrail_sensitive_after_sales"
    )
    after_sales_risk_tags = [
        str(item) for item in list(skill_guardrail.get("risk_tags") or []) if isinstance(item, str)
    ]

    if _matches_sensitive_after_sales_dispute(request.message):
        risk_tags.append(after_sales_risk_tags[0] if after_sales_risk_tags else "sensitive_after_sales")
        answer = render_prompt(
            after_sales_handoff_prompt,
            selector=selector,
        )
        action = "handoff"
        confidence = min(confidence, 0.45)
        confidence_level = classify_confidence(confidence)
        risk_level = "high"
    else:
        for rule in GUARDRAIL_RULES:
            if any(keyword in request.message for keyword in rule["keywords"]):
                risk_tags.append(str(rule["tag"]))
                answer = render_prompt(
                    str(rule["answer_template"]),
                    selector=selector,
                )
                action = str(rule["forced_action"])
                confidence = min(confidence, float(rule["max_confidence"]))
                confidence_level = classify_confidence(confidence)
                risk_level = str(rule["risk_level"])
                break

    if not state.get("retrieval_hits") and not tool_success:
        risk_tags.append(
            after_sales_risk_tags[1]
            if len(after_sales_risk_tags) > 1
            else "insufficient_knowledge"
        )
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
        "prompt_versions": _merge_prompt_versions(state),
    }


def _matches_sensitive_after_sales_dispute(message: str) -> bool:
    return any(keyword in message for keyword in _AFTER_SALES_DISPUTE_KEYWORDS) and any(
        keyword in message for keyword in _AFTER_SALES_DISPUTE_CONTEXT
    )


def _merge_prompt_versions(state: AgentState) -> dict[str, str]:
    prompt_versions = dict(state.get("prompt_versions") or {})
    prompt_versions.update(get_prompt_trace())
    return prompt_versions
