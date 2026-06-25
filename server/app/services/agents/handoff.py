from __future__ import annotations

from app.schemas.ticket import HandoffEvidenceItem, HandoffPayload, HandoffToolCallItem
from app.services.agents.state import AgentState


def build_handoff_payload(state: AgentState) -> HandoffPayload:
    reason = _resolve_handoff_reason(state)
    scenario = state.get("scenario")
    conversation_stage = state.get("conversation_stage")
    resolved_facts = dict(state.get("resolved_facts") or {})
    missing_slots = list(state.get("missing_slots") or [])
    evidence = [
        HandoffEvidenceItem(
            title=hit.title,
            category=hit.category,
            score=round(float(hit.score), 4),
        )
        for hit in list(state.get("retrieval_hits") or [])[:3]
    ]
    tool_calls = [
        HandoffToolCallItem(
            tool_name=str(result.get("tool_name") or "unknown_tool"),
            status=(
                str(result.get("status"))
                if result.get("status") is not None
                else None
            ),
            summary=_summarize_tool_result(result),
        )
        for result in list(state.get("tool_results") or [])
    ]
    summary = _build_summary(
        scenario=scenario,
        reason=reason,
        resolved_facts=resolved_facts,
        missing_slots=missing_slots,
        tool_calls=tool_calls,
        evidence=evidence,
    )
    return HandoffPayload(
        summary=summary,
        scenario=scenario,
        conversation_stage=conversation_stage,
        handoff_reason=reason,
        customer_message=state["request"].message,
        draft_answer=state.get("draft_answer") or state.get("answer"),
        risk_level=state.get("risk_level"),
        risk_tags=list(state.get("risk_tags") or []),
        resolved_facts=resolved_facts,
        missing_slots=missing_slots,
        evidence=evidence,
        tool_calls=tool_calls,
    )


def _resolve_handoff_reason(state: AgentState) -> str | None:
    if state.get("handoff_reason"):
        return str(state["handoff_reason"])
    if state.get("decision_reason"):
        return str(state["decision_reason"])
    risk_tags = list(state.get("risk_tags") or [])
    if risk_tags:
        return "、".join(risk_tags)
    if state.get("risk_level"):
        return str(state["risk_level"])
    return None


def _summarize_tool_result(result: dict[str, object]) -> str | None:
    status = result.get("status")
    data = dict(result.get("data") or {})
    if status == "success" and data:
        if data.get("latest_node"):
            return f"最新节点：{data['latest_node']}"
        if data.get("refund_status"):
            return f"退款状态：{data['refund_status']}"
    if status == "failed":
        if result.get("error_message"):
            return str(result["error_message"])
        return "工具调用失败"
    if status == "empty":
        return "工具未查询到结果"
    return None


def _build_summary(
    *,
    scenario: str | None,
    reason: str | None,
    resolved_facts: dict[str, object],
    missing_slots: list[str],
    tool_calls: list[HandoffToolCallItem],
    evidence: list[HandoffEvidenceItem],
) -> str:
    parts: list[str] = []
    if scenario:
        parts.append(f"场景：{scenario}")
    if reason:
        parts.append(f"原因：{reason}")
    if resolved_facts:
        fact_summary = "，".join(
            f"{key}={value}"
            for key, value in list(resolved_facts.items())[:4]
        )
        parts.append(f"已确认信息：{fact_summary}")
    if missing_slots:
        parts.append(f"待补充：{'、'.join(missing_slots)}")
    if tool_calls:
        tool_summary = "；".join(
            filter(
                None,
                [
                    f"{item.tool_name}({item.status or 'unknown'}) {item.summary or ''}".strip()
                    for item in tool_calls[:2]
                ],
            )
        )
        if tool_summary:
            parts.append(f"工具执行：{tool_summary}")
    if evidence:
        parts.append(
            "参考知识：" + "、".join(item.title for item in evidence[:2])
        )
    return "；".join(parts) if parts else "需要人工客服进一步跟进当前会话。"
