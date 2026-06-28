from __future__ import annotations

from uuid import uuid4

from app.schemas.chat import ChatRequest
from app.schemas.retrieval import RetrievalTrace
from app.services.agents.retrieval import retrieve_knowledge


def test_retrieve_knowledge_ignores_non_knowledge_category_hint(
    monkeypatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_search(db, tenant_id, payload):  # noqa: ANN001
        captured["category"] = payload.category
        return type(
            "FakeResult",
            (),
            {
                "hits": [],
                "trace": RetrievalTrace(
                    mode=payload.mode,
                    normalized_query=payload.query,
                    filters={},
                    query_terms=[],
                    recall_summary={},
                    rerank_summary={},
                    hit_count=0,
                    has_conflict=False,
                    final_hits=[],
                    hit_details=[],
                    retrieval_reason="test",
                ),
            },
        )()

    monkeypatch.setattr(
        "app.services.agents.retrieval.search_knowledge_with_trace",
        fake_search,
    )

    retrieve_knowledge(
        db=None,
        tenant_id=uuid4(),
        state={
            "request": ChatRequest(message="耳机进水了还能保修吗？"),
            "normalized_query": "耳机进水了还能保修吗？",
            "category_hint": "after_sales",
        },
    )

    assert captured["category"] is None


def test_retrieve_knowledge_keeps_supported_category_hint(
    monkeypatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_search(db, tenant_id, payload):  # noqa: ANN001
        captured["category"] = payload.category
        return type(
            "FakeResult",
            (),
            {
                "hits": [],
                "trace": RetrievalTrace(
                    mode=payload.mode,
                    normalized_query=payload.query,
                    filters={"category": payload.category},
                    query_terms=[],
                    recall_summary={},
                    rerank_summary={},
                    hit_count=0,
                    has_conflict=False,
                    final_hits=[],
                    hit_details=[],
                    retrieval_reason="test",
                ),
            },
        )()

    monkeypatch.setattr(
        "app.services.agents.retrieval.search_knowledge_with_trace",
        fake_search,
    )

    retrieve_knowledge(
        db=None,
        tenant_id=uuid4(),
        state={
            "request": ChatRequest(message="订单完成后还能补开发票吗？"),
            "normalized_query": "订单完成后还能补开发票吗？",
            "category_hint": "policy",
        },
    )

    assert captured["category"] == "policy"


def test_retrieve_knowledge_builds_metadata_hints_for_after_sales_rule(
    monkeypatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_search(db, tenant_id, payload):  # noqa: ANN001
        captured["category"] = payload.category
        captured["knowledge_types"] = payload.knowledge_types
        captured["domain_candidates"] = payload.domain_candidates
        captured["journey_stage"] = payload.journey_stage
        return type(
            "FakeResult",
            (),
            {
                "hits": [],
                "trace": RetrievalTrace(
                    mode=payload.mode,
                    normalized_query=payload.query,
                    filters={},
                    query_terms=[],
                    recall_summary={},
                    rerank_summary={},
                    hit_count=0,
                    has_conflict=False,
                    final_hits=[],
                    hit_details=[],
                    retrieval_reason="test",
                ),
            },
        )()

    monkeypatch.setattr(
        "app.services.agents.retrieval.search_knowledge_with_trace",
        fake_search,
    )

    retrieve_knowledge(
        db=None,
        tenant_id=uuid4(),
        state={
            "request": ChatRequest(message="耳机进水了还能保修吗？"),
            "normalized_query": "耳机进水了还能保修吗？",
            "scenario": "policy_qa",
            "category_hint": "after_sales",
            "route_signals": {"detected_topics": ["after_sales", "product"]},
        },
    )

    assert captured["category"] is None
    assert captured["knowledge_types"] == ["policy"]
    assert captured["domain_candidates"] == ["after_sales", "product"]
    assert captured["journey_stage"] == "after_sales"
