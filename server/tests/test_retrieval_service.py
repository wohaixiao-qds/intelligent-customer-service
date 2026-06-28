from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeVersion
from app.schemas.retrieval import RetrievalQueryRequest
from app.services.retrieval_service import (
    _build_postgres_tsquery_text,
    _ScoredChunk,
    search_knowledge_with_trace,
)


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            KnowledgeDocument.__table__,
            KnowledgeVersion.__table__,
            KnowledgeChunk.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def _add_published_chunk(
    db: Session,
    *,
    tenant_id,
    title: str,
    category: str,
    content: str,
    keywords: list[str],
    priority: int = 50,
    effective_from: datetime | None = None,
    effective_to: datetime | None = None,
    extra_metadata: dict[str, object] | None = None,
) -> tuple[KnowledgeDocument, KnowledgeVersion, KnowledgeChunk]:
    document = KnowledgeDocument(
        tenant_id=tenant_id,
        title=title,
        category=category,
        tags=[],
        source="manual",
        status="published",
        priority=priority,
        effective_from=effective_from,
        effective_to=effective_to,
        extra_metadata=extra_metadata or {},
    )
    db.add(document)
    db.flush()

    version = KnowledgeVersion(
        document_id=document.id,
        version="v1.0",
        content=content,
        change_summary="seed",
        is_active=True,
        published_at=datetime.now(UTC),
    )
    db.add(version)
    db.flush()

    document.current_version_id = version.id
    chunk = KnowledgeChunk(
        document_id=document.id,
        version_id=version.id,
        chunk_index=0,
        content=content,
        summary=content[:20],
        keywords=keywords,
        token_count=len(content),
        embedding=None,
        extra_metadata={},
        created_at=datetime.now(UTC),
    )
    db.add(chunk)
    db.commit()
    return document, version, chunk


def test_search_knowledge_with_trace_filters_by_category_and_effective_time() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()

    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="退款规则",
        category="policy",
        content="退款需要满足七天无理由和商品完好。",
        keywords=["退款", "七天无理由"],
    )
    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="耳机规格",
        category="product",
        content="蓝牙耳机支持降噪和快充。",
        keywords=["耳机", "降噪"],
    )
    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="过期活动规则",
        category="campaign",
        content="旧活动优惠券仅限上月使用。",
        keywords=["优惠券", "活动"],
        effective_to=datetime(2025, 1, 1, tzinfo=UTC),
    )

    result = search_knowledge_with_trace(
        db,
        tenant.id,
        RetrievalQueryRequest(
            query="退款规则是什么",
            mode="keyword",
            category="policy",
            effective_at=datetime(2026, 6, 24, tzinfo=UTC),
        ),
    )

    assert len(result.hits) == 1
    assert result.hits[0].title == "退款规则"
    assert result.trace.hit_count == 1
    assert result.trace.filters["category"] == "policy"
    assert result.trace.retrieval_reason == "keyword_recall_only"


def test_search_knowledge_with_trace_hybrid_merges_keyword_and_vector_hits(monkeypatch) -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo Hybrid", slug="demo-hybrid")
    db.add(tenant)
    db.commit()

    chunk_id_a = uuid4()
    chunk_id_b = uuid4()
    document_id = uuid4()
    version_id = uuid4()
    now = datetime.now(UTC)

    keyword_hits = [
        _ScoredChunk(
            chunk_id=chunk_id_a,
            document_id=document_id,
            version_id=version_id,
            title="退款规则",
            category="policy",
            content="退款需要满足七天无理由。",
            source="manual",
            updated_at=now,
            score=1.2,
            source_type="keyword",
            priority=40,
            effective_score=0.7,
            match_reason=["关键词命中: 退款"],
        ),
        _ScoredChunk(
            chunk_id=chunk_id_b,
            document_id=document_id,
            version_id=version_id,
            title="售后流程",
            category="sop",
            content="售后流程需要提交工单。",
            source="manual",
            updated_at=now,
            score=0.6,
            source_type="keyword",
            priority=90,
            effective_score=1.0,
            match_reason=["关键词命中: 售后"],
        ),
    ]
    vector_hits = [
        _ScoredChunk(
            chunk_id=chunk_id_b,
            document_id=document_id,
            version_id=version_id,
            title="售后流程",
            category="sop",
            content="售后流程需要提交工单。",
            source="manual",
            updated_at=now,
            score=0.95,
            source_type="vector",
            priority=90,
            effective_score=1.0,
            match_reason=["语义向量匹配"],
        ),
        _ScoredChunk(
            chunk_id=chunk_id_a,
            document_id=document_id,
            version_id=version_id,
            title="退款规则",
            category="policy",
            content="退款需要满足七天无理由。",
            source="manual",
            updated_at=now,
            score=0.4,
            source_type="vector",
            priority=40,
            effective_score=0.7,
            match_reason=["语义向量匹配"],
        ),
    ]

    monkeypatch.setattr(
        "app.services.retrieval_service._keyword_search",
        lambda db, tenant_id, payload, terms=None: keyword_hits,
    )
    monkeypatch.setattr(
        "app.services.retrieval_service._vector_search",
        lambda db, tenant_id, payload: vector_hits,
    )

    result = search_knowledge_with_trace(
        db,
        tenant.id,
        RetrievalQueryRequest(query="退款售后规则", mode="hybrid"),
    )

    assert len(result.hits) == 2
    assert result.hits[0].title == "售后流程"
    assert result.hits[0].source_type == "hybrid"
    assert result.trace.retrieval_reason == "hybrid_recall_rule_fusion"
    assert result.trace.recall_summary["keyword_hit_count"] == 2
    assert result.trace.recall_summary["vector_hit_count"] == 2
    assert result.trace.rerank_summary["weights"]["priority"] == 0.1
    assert result.trace.rerank_summary["weights"]["effective_time"] == 0.1
    assert result.trace.rerank_summary["weights"]["metadata"] == 0.1
    first_priority = result.trace.hit_details[0]["score_breakdown"]["priority_score"]
    second_priority = result.trace.hit_details[1]["score_breakdown"]["priority_score"]
    assert first_priority > second_priority


def test_search_knowledge_with_trace_keyword_rerank_uses_priority_and_effective_time() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo Priority", slug="demo-priority")
    db.add(tenant)
    db.commit()

    now = datetime(2026, 6, 24, tzinfo=UTC)
    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="常规退款规则",
        category="policy",
        content="退款需要提供订单号并满足七天无理由。",
        keywords=["退款", "订单号"],
        priority=40,
    )
    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="高优先级活动退款规则",
        category="policy",
        content="退款需要提供订单号并满足七天无理由。",
        keywords=["退款", "订单号"],
        priority=90,
        effective_to=datetime(2026, 6, 28, tzinfo=UTC),
    )

    result = search_knowledge_with_trace(
        db,
        tenant.id,
        RetrievalQueryRequest(
            query="退款需要订单号吗",
            mode="keyword",
            category="policy",
            effective_at=now,
        ),
    )

    assert len(result.hits) == 2
    assert result.hits[0].title == "高优先级活动退款规则"
    assert result.trace.rerank_summary["strategy"] == "keyword_business_rerank"
    top_hit = result.trace.hit_details[0]
    assert top_hit["score_breakdown"]["priority_score"] > 0.8
    assert top_hit["score_breakdown"]["effective_time_score"] >= 0.9
    assert top_hit["score_breakdown"]["metadata_weight"] == 0.1


def test_search_knowledge_with_trace_metadata_boost_prefers_matching_domain_and_stage() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo Metadata", slug="demo-metadata")
    db.add(tenant)
    db.commit()

    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="售后保修规则",
        category="policy",
        content="耳机进水后保修需要结合保修范围和检测结论判断。",
        keywords=["耳机", "进水", "保修"],
        priority=50,
        extra_metadata={
            "domain": "after_sales",
            "journey_stage": "after_sales",
            "knowledge_type": "policy",
        },
    )
    _add_published_chunk(
        db,
        tenant_id=tenant.id,
        title="通用保修条款",
        category="policy",
        content="耳机进水后保修需要结合保修范围和检测结论判断。",
        keywords=["耳机", "进水", "保修"],
        priority=50,
        extra_metadata={
            "domain": "product",
            "journey_stage": "pre_purchase",
            "knowledge_type": "policy",
        },
    )

    result = search_knowledge_with_trace(
        db,
        tenant.id,
        RetrievalQueryRequest(
            query="耳机进水了还能保修吗？",
            mode="keyword",
            knowledge_types=["policy"],
            domain_candidates=["after_sales", "product"],
            journey_stage="after_sales",
        ),
    )

    assert result.hits
    assert result.hits[0].title == "售后保修规则"
    assert result.trace.filters["knowledge_types"] == ["policy"]
    assert result.trace.filters["domain_candidates"] == ["after_sales", "product"]


def test_search_knowledge_with_trace_marks_conflict_when_top_scores_are_close(monkeypatch) -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo Conflict", slug="demo-conflict")
    db.add(tenant)
    db.commit()

    now = datetime.now(UTC)
    document_id = uuid4()
    version_id = uuid4()
    chunk_id_a = uuid4()
    chunk_id_b = uuid4()

    monkeypatch.setattr(
        "app.services.retrieval_service._keyword_search",
        lambda db, tenant_id, payload, terms=None: [],
    )
    monkeypatch.setattr(
        "app.services.retrieval_service._vector_search",
        lambda db, tenant_id, payload: [],
    )
    monkeypatch.setattr(
        "app.services.retrieval_service._hybrid_search",
        lambda db, tenant_id, payload, terms=None: (
            [
                _ScoredChunk(
                    chunk_id=chunk_id_a,
                    document_id=document_id,
                    version_id=version_id,
                    title="规则A",
                    category="policy",
                    content="规则A",
                    source="manual",
                    updated_at=now,
                    score=0.82,
                    source_type="hybrid",
                ),
                _ScoredChunk(
                    chunk_id=chunk_id_b,
                    document_id=document_id,
                    version_id=version_id,
                    title="规则B",
                    category="policy",
                    content="规则B",
                    source="manual",
                    updated_at=now,
                    score=0.79,
                    source_type="hybrid",
                ),
            ],
            [],
            [],
        ),
    )

    result = search_knowledge_with_trace(
        db,
        tenant.id,
        RetrievalQueryRequest(query="规则冲突怎么处理", mode="hybrid"),
    )

    assert result.trace.has_conflict is True
    assert result.trace.rerank_summary["has_conflict"] is True
    assert result.trace.rerank_summary["top_score_delta"] == 0.03


def test_build_postgres_tsquery_text_joins_unique_terms() -> None:
    tsquery = _build_postgres_tsquery_text(["优惠券", "退款", "退款", "A123"])

    assert tsquery == "优惠券 | 退款 | A123"
