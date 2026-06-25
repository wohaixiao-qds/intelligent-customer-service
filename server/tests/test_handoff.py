from app.schemas.chat import ChatRequest
from app.services.agents.guardrail import apply_guardrail
from app.services.agents.handoff import build_handoff_payload


def test_build_handoff_payload_contains_structured_summary() -> None:
    payload = build_handoff_payload(
        {
            "request": ChatRequest(message="我要投诉这个订单并要求赔偿"),
            "scenario": "complaint_escalation",
            "conversation_stage": "handoff",
            "decision_reason": "投诉升级场景优先转人工处理。",
            "resolved_facts": {"order_id": "A123456"},
            "missing_slots": ["proof_material"],
            "risk_level": "high",
            "risk_tags": ["sensitive_after_sales"],
            "tool_results": [
                {
                    "tool_name": "query_logistics",
                    "status": "success",
                    "data": {"latest_node": "上海分拨中心"},
                }
            ],
        }
    )

    assert payload.handoff_reason == "投诉升级场景优先转人工处理。"
    assert payload.resolved_facts["order_id"] == "A123456"
    assert payload.tool_calls[0].summary == "最新节点：上海分拨中心"
    assert "场景：complaint_escalation" in payload.summary


def test_guardrail_handoff_includes_handoff_payload() -> None:
    state = apply_guardrail(
        {
            "request": ChatRequest(message="我要投诉并要求赔偿"),
            "answer": "原始回答",
            "draft_answer": "原始回答",
            "action": "reply",
            "confidence": 0.91,
            "conversation_stage": "resolving",
            "decision_reason": "命中敏感投诉关键词。",
            "retrieval_hits": [],
            "tool_results": [],
        }
    )

    assert state["action"] == "handoff"
    assert state["handoff_payload"].handoff_reason is not None
    assert "原因：" in state["handoff_payload"].summary
