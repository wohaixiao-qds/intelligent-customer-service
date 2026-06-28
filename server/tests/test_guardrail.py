from app.schemas.chat import ChatRequest
from app.services.agents.guardrail import apply_guardrail


def test_guardrail_forces_handoff_for_sensitive_after_sales_request() -> None:
    state = apply_guardrail(
        {
            "request": ChatRequest(message="我要投诉并要求赔偿"),
            "selected_skill": "after_sales",
            "skill_metadata": {
                "guardrail": {
                    "risk_tags": ["sensitive_after_sales", "insufficient_knowledge"],
                    "handoff_prompt": "guardrail_sensitive_after_sales",
                }
            },
            "answer": "原始回答",
            "action": "reply",
            "confidence": 0.91,
            "confidence_level": "high",
            "retrieval_hits": [],
            "tool_results": [],
        }
    )

    assert state["action"] == "handoff"
    assert state["confidence_level"] == "low"
    assert state["risk_level"] == "high"
    assert "sensitive_after_sales" in state["risk_tags"]
    assert "转人工客服" in state["answer"]


def test_guardrail_forces_handoff_for_after_sales_dispute_request() -> None:
    state = apply_guardrail(
        {
            "request": ChatRequest(message="你们说不是质量问题我不认可"),
            "selected_skill": "after_sales",
            "skill_metadata": {
                "guardrail": {
                    "risk_tags": ["sensitive_after_sales", "insufficient_knowledge"],
                    "handoff_prompt": "guardrail_sensitive_after_sales",
                }
            },
            "answer": "原始回答",
            "action": "reply",
            "confidence": 0.91,
            "confidence_level": "high",
            "retrieval_hits": [],
            "tool_results": [],
        }
    )

    assert state["action"] == "handoff"
    assert state["risk_level"] == "high"
    assert "sensitive_after_sales" in state["risk_tags"]
    assert "继续跟进处理" in state["answer"]
