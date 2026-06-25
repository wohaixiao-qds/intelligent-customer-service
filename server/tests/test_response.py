from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.schemas.chat import ChatRequest
from app.schemas.retrieval import RetrievalHit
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
