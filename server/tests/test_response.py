from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.core import config as config_module
from app.schemas.chat import ChatRequest
from app.schemas.retrieval import RetrievalHit
from app.services.agents import llm_response as llm_response_module
from app.services.agents.response import build_response


def _make_hit(
    *,
    title: str,
    score: float,
    category: str = "policy",
) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=uuid4(),
        document_id=uuid4(),
        version_id=uuid4(),
        title=title,
        category=category,
        content=f"{title} 内容",
        score=score,
        source_type="hybrid",
        source="test",
        updated_at=datetime.now(UTC),
    )


class _FakeLLMResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class _FakeLLMGateway:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text

    def generate(self, request, model_route=None):
        return _FakeLLMResponse(self.output_text)


class _RaisingLLMGateway:
    def generate(self, request, model_route=None):
        raise RuntimeError("Request timed out.")


def test_build_response_skips_low_relevance_supporting_citation() -> None:
    top_hit = _make_hit(title="退款到账时效说明", score=0.95)
    weak_support = _make_hit(title="发票开具与补开规则", score=0.4)

    state = build_response(
        {
            "request": ChatRequest(message="退款审核通过后多久到账？"),
            "normalized_query": "退款审核通过后多久到账？",
            "retrieval_hits": [top_hit, weak_support],
        }
    )

    assert len(state["citations"]) == 1
    assert state["citations"][0].title == "退款到账时效说明"


def test_build_response_clarifies_account_order_lookup_without_account_context() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "scenario": "account_order_list_lookup",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "missing_slots",
        }
    )

    assert state["action"] == "clarify"
    assert "未签收订单" in state["answer"]


def test_build_response_renders_account_order_list_tool_answer() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "scenario": "account_order_list_lookup",
            "next_action": "reply",
            "response_mode": "direct_response",
            "tool_results": [
                {
                    "tool_name": "query_account_orders",
                    "status": "success",
                    "data": {
                        "unsigned_count": 2,
                        "orders": [
                            {
                                "order_id": "A20260625001",
                                "product_name": "蓝牙耳机 Pro",
                                "shipping_status": "待签收",
                                "latest_node": "已到达上海浦东营业部，等待派送",
                                "estimated_delivery": "2026-06-26",
                            }
                        ],
                    },
                }
            ],
        }
    )

    assert state["action"] == "reply"
    assert "未签收订单的最新情况" in state["answer"]
    assert "A20260625001" in state["answer"]


def test_build_response_clarifies_after_sales_progress_without_lookup_key() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="帮我查下售后进度"),
            "scenario": "after_sales_progress",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "missing_slots",
            "route_signals": {"detected_topics": ["after_sales"]},
        }
    )

    assert state["action"] == "clarify"
    assert "售后单号" in state["answer"]


def test_build_response_clarifies_after_sales_apply_with_only_order_id() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="订单号 A123456，帮我申请售后"),
            "scenario": "after_sales_apply",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "missing_slots",
            "resolved_facts": {"order_id": "A123456"},
            "missing_slots": ["after_sales_type", "issue_description"],
        }
    )

    assert state["action"] == "clarify"
    assert "退货、换货还是维修" in state["answer"]
    assert "具体问题" in state["answer"]
    assert "订单号" not in state["answer"]


def test_build_response_clarifies_after_sales_apply_with_only_type() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="我要申请换货"),
            "scenario": "after_sales_apply",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "missing_slots",
            "resolved_facts": {"after_sales_type": "换货"},
            "missing_slots": ["order_id", "issue_description"],
        }
    )

    assert state["action"] == "clarify"
    assert "订单号" in state["answer"]
    assert "问题现象" in state["answer"]
    assert "退货、换货还是维修" not in state["answer"]


def test_build_response_clarifies_after_sales_apply_with_only_issue_description_missing() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="订单号 A123456 我要申请换货"),
            "scenario": "after_sales_apply",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "missing_slots",
            "resolved_facts": {"order_id": "A123456", "after_sales_type": "换货"},
            "missing_slots": ["issue_description"],
        }
    )

    assert state["action"] == "clarify"
    assert "具体问题" in state["answer"]
    assert "订单号" not in state["answer"]
    assert "退货、换货还是维修" not in state["answer"]


def test_build_response_renders_after_sales_apply_boundary_when_slots_ready() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="订单号 A123456 我要申请换货，屏幕碎了而且有明显划痕"),
            "selected_skill": "after_sales",
            "skill_metadata": {
                "response_prompts": {
                    "apply_boundary_answer": "after_sales_apply_boundary_answer",
                    "handoff_summary": "after_sales_handoff_summary",
                    "progress_tool_answer": "tool_after_sales_progress_answer",
                    "clarify_apply": "clarify_after_sales_apply",
                    "clarify_progress": "clarify_after_sales_progress",
                }
            },
            "scenario": "after_sales_apply",
            "next_action": "reply",
            "response_mode": "direct_response",
            "clarify_reason_code": "after_sales_apply_intake_ready",
            "resolved_facts": {
                "order_id": "A123456",
                "after_sales_type": "换货",
                "issue_description": "屏幕碎了而且有明显划痕",
            },
        }
    )

    assert state["action"] == "reply"
    assert "A123456" in state["answer"]
    assert "换货" in state["answer"]
    assert "屏幕碎了而且有明显划痕" in state["answer"]
    assert "还不能直接创建正式售后单" in state["answer"]


def test_build_response_renders_after_sales_handoff_summary_prompt() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="我要投诉这次售后处理结果"),
            "selected_skill": "after_sales",
            "skill_metadata": {
                "response_prompts": {
                    "apply_boundary_answer": "after_sales_apply_boundary_answer",
                    "handoff_summary": "after_sales_handoff_summary",
                    "progress_tool_answer": "tool_after_sales_progress_answer",
                    "clarify_apply": "clarify_after_sales_apply",
                    "clarify_progress": "clarify_after_sales_progress",
                }
            },
            "scenario": "complaint_escalation",
            "next_action": "handoff",
            "response_mode": "direct_response",
            "decision_reason": "投诉升级场景优先转人工处理。",
            "resolved_facts": {"order_id": "A123456"},
        }
    )

    assert state["action"] == "handoff"
    assert "人工客服继续跟进" in state["answer"]
    assert "场景：" in state["answer"]


def test_build_response_renders_after_sales_progress_tool_answer() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="售后单号 AS20260626001 到哪一步了"),
            "scenario": "after_sales_progress",
            "next_action": "reply",
            "response_mode": "direct_response",
            "tool_results": [
                {
                    "tool_name": "query_after_sales_case",
                    "status": "success",
                    "data": {
                        "case_status": "处理中",
                        "latest_node": "售后单已审核通过，等待检测",
                        "next_step": "检测完成后会继续更新维修结果",
                    },
                }
            ],
        }
    )

    assert state["action"] == "reply"
    assert "最新售后进展" in state["answer"]
    assert "等待检测" in state["answer"]


def test_build_response_returns_generic_clarify_for_unknown_scenario() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="这个情况怎么算"),
            "scenario": "unknown_qa",
            "next_action": "clarify",
            "response_mode": "direct_response",
        }
    )

    assert state["action"] == "clarify"
    assert "补充更具体的信息" in state["answer"]


def test_build_response_answers_memory_recall_for_order_id() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="我刚才的订单号是多少"),
            "scenario": "memory_recall",
            "next_action": "reply",
            "response_mode": "direct_response",
            "memory_recall_target": "order_id",
            "resolved_facts": {"order_id": "A123456"},
            "task_card": {
                "domain": "transaction",
                "scenario": "order_tracking",
                "status": "query_ready",
            },
        }
    )

    assert state["action"] == "reply"
    assert "A123456" in state["answer"]


def test_build_response_answers_memory_recall_for_missing_slots() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="你刚才让我补什么信息"),
            "scenario": "memory_recall",
            "next_action": "reply",
            "response_mode": "direct_response",
            "memory_recall_target": "missing_slots",
            "resolved_facts": {
                "order_id": "A123456",
                "after_sales_type": "换货",
            },
            "missing_slots": ["issue_description"],
            "task_card": {
                "domain": "after_sales",
                "scenario": "after_sales_apply",
                "status": "collecting_slots",
            },
        }
    )

    assert state["action"] == "reply"
    assert "问题描述" in state["answer"]


def test_build_response_clarifies_rule_vs_execution_for_invoice_request() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="帮我开个发票"),
            "normalized_query": "帮我开个发票",
            "scenario": "policy_qa",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "answerability_guard",
            "route_signals": {"detected_topics": ["policy"]},
        }
    )

    assert state["action"] == "clarify"
    assert "开票/补开发票规则" in state["answer"]


def test_build_response_clarifies_parallel_requests_before_answering() -> None:
    state = build_response(
        {
            "request": ChatRequest(message="优惠券退款怎么算，顺便帮我查下订单到哪了"),
            "normalized_query": "优惠券退款怎么算，顺便帮我查下订单到哪了",
            "scenario": "campaign_qa",
            "next_action": "clarify",
            "response_mode": "direct_response",
            "clarify_reason_code": "route_ambiguous",
            "route_signals": {
                "multi_intent": True,
                "detected_topics": ["campaign", "refund", "order"],
            },
        }
    )

    assert state["action"] == "clarify"
    assert "多个并列诉求" in state["answer"]


def test_build_response_uses_same_document_support_for_after_sales_question() -> None:
    document_id = uuid4()
    version_id = uuid4()
    top_hit = RetrievalHit(
        chunk_id=uuid4(),
        document_id=document_id,
        version_id=version_id,
        title="蓝牙耳机保修说明",
        category="product",
        content="蓝牙耳机整机提供 12 个月有限保修，覆盖非人为造成的性能故障。",
        score=0.95,
        source_type="hybrid",
        source="test",
        updated_at=datetime.now(UTC),
    )
    support_hit = RetrievalHit(
        chunk_id=uuid4(),
        document_id=document_id,
        version_id=version_id,
        title="蓝牙耳机保修说明",
        category="product",
        content="以下情况不在免费保修范围：进水受潮。若用户反馈进水问题，应明确告知需转付费检测。",
        score=0.18,
        source_type="hybrid",
        source="test",
        updated_at=datetime.now(UTC),
    )

    state = build_response(
        {
            "request": ChatRequest(message="蓝牙耳机进水了 能修吗"),
            "normalized_query": "蓝牙耳机进水了 能修吗",
            "retrieval_hits": [top_hit, support_hit],
        }
    )

    assert state["action"] == "reply"
    assert "进水受潮" in state["answer"]


def test_build_response_uses_llm_answer_when_enabled(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_response_enabled", True)
    monkeypatch.setattr(
        llm_response_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway("这是 LLM 生成的企业级答案。"),
    )

    top_hit = _make_hit(title="退款到账时效说明", score=0.95)
    state = build_response(
        {
            "request": ChatRequest(message="退款审核通过后多久到账？"),
            "normalized_query": "退款审核通过后多久到账？",
            "retrieval_hits": [top_hit],
        }
    )

    assert state["action"] == "reply"
    assert state["answer"] == "这是 LLM 生成的企业级答案。"


def test_build_response_keeps_template_answer_when_llm_disabled(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_response_enabled", False)
    monkeypatch.setattr(
        llm_response_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway("不应该被使用"),
    )

    top_hit = _make_hit(title="退款到账时效说明", score=0.95)
    state = build_response(
        {
            "request": ChatRequest(message="退款审核通过后多久到账？"),
            "normalized_query": "退款审核通过后多久到账？",
            "retrieval_hits": [top_hit],
        }
    )

    assert "退款到账时效说明" in state["answer"]
    assert "不应该被使用" not in state["answer"]


def test_build_response_falls_back_to_template_when_llm_returns_empty(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_response_enabled", True)
    monkeypatch.setattr(
        llm_response_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway("   "),
    )

    top_hit = _make_hit(title="退款到账时效说明", score=0.95)
    state = build_response(
        {
            "request": ChatRequest(message="退款审核通过后多久到账？"),
            "normalized_query": "退款审核通过后多久到账？",
            "retrieval_hits": [top_hit],
        }
    )

    assert "退款到账时效说明" in state["answer"]


def test_build_response_falls_back_to_template_when_llm_raises(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_response_enabled", True)
    monkeypatch.setattr(
        llm_response_module,
        "get_model_gateway",
        lambda: _RaisingLLMGateway(),
    )

    top_hit = _make_hit(title="退款到账时效说明", score=0.95)
    state = build_response(
        {
            "request": ChatRequest(message="退款审核通过后多久到账？"),
            "normalized_query": "退款审核通过后多久到账？",
            "retrieval_hits": [top_hit],
        }
    )

    assert state["action"] == "reply"
    assert "退款到账时效说明" in state["answer"]
