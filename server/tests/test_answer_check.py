from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.schemas.chat import ChatRequest
from app.schemas.retrieval import RetrievalHit
from app.services.agents.answer_check import check_answer_alignment


def _make_hit(*, title: str, content: str, category: str, score: float = 0.91) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=uuid4(),
        document_id=uuid4(),
        version_id=uuid4(),
        title=title,
        category=category,
        content=content,
        score=score,
        source_type="hybrid",
        source="test",
        updated_at=datetime.now(UTC),
    )


def test_answer_check_blocks_off_topic_campaign_hit_for_order_query() -> None:
    hit = _make_hit(
        title="新客首单优惠券规则",
        content="优惠券仅限首单商品使用。",
        category="campaign",
    )

    state = check_answer_alignment(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
            "scenario": "order_tracking",
            "retrieval_hits": [hit],
        }
    )

    assert state["answer_alignment"] == "off_topic"
    assert state["next_action"] == "clarify"
    assert state["clarify_reason_code"] == "off_topic_answer"


def test_answer_check_allows_aligned_order_hit() -> None:
    hit = _make_hit(
        title="订单签收状态说明",
        content="订单签收前可查看物流最新节点和签收状态。",
        category="policy",
    )

    state = check_answer_alignment(
        {
            "request": ChatRequest(message="帮我查一下订单为什么还没签收"),
            "normalized_query": "帮我查一下订单为什么还没签收",
            "scenario": "order_tracking",
            "retrieval_hits": [hit],
        }
    )

    assert state["answer_alignment"] == "aligned"
    assert state["topic_signals"]["query_topics"] == ["order"]


def test_answer_check_allows_after_sales_warranty_hit_for_product_query() -> None:
    hit = _make_hit(
        title="蓝牙耳机保修说明",
        content="以下情况不在免费保修范围：进水受潮、人为摔损。若用户反馈进水问题，应明确告知需转付费检测。",
        category="product",
    )

    state = check_answer_alignment(
        {
            "request": ChatRequest(message="蓝牙耳机进水了 能修吗"),
            "normalized_query": "蓝牙耳机进水了 能修吗",
            "scenario": "product_qa",
            "retrieval_hits": [hit],
        }
    )

    assert state["answer_alignment"] == "aligned"
    assert "after_sales" in state["topic_signals"]["query_topics"]
    assert "after_sales" in state["topic_signals"]["hit_topics"]
