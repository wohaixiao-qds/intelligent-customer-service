from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import Select, Text, cast, func, literal, or_, select
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeVersion
from app.policies.rules import (
    RETRIEVAL_CONFLICT_DELTA_THRESHOLD,
)
from app.schemas.retrieval import RetrievalHit, RetrievalQueryRequest, RetrievalTrace
from app.services.chunking import _extract_keywords
from app.services.embedding import embed_text

SourceType = Literal["keyword", "vector", "hybrid"]


@dataclass(slots=True)
class _ScoredChunk:
    chunk_id: UUID
    document_id: UUID
    version_id: UUID
    title: str
    category: str
    content: str
    source: str
    updated_at: datetime
    score: float
    source_type: SourceType
    priority: int = 50
    effective_score: float = 0.7
    metadata_score: float = 0.0
    score_breakdown: dict[str, float | int] = field(default_factory=dict)
    match_reason: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SearchKnowledgeResult:
    hits: list[RetrievalHit]
    trace: RetrievalTrace


def search_knowledge(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
) -> list[RetrievalHit]:
    return search_knowledge_with_trace(db, tenant_id, payload).hits


def search_knowledge_with_trace(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
) -> SearchKnowledgeResult:
    filter_summary = _build_filter_summary(tenant_id, payload)
    query_terms = _build_search_terms(payload.query)
    keyword_strategy = _keyword_strategy(db)

    if payload.mode == "keyword":
        keyword_hits = _keyword_search(db, tenant_id, payload, query_terms)
        reranked_hits = _rerank_single_route(keyword_hits, route="keyword")
        has_conflict = _detect_conflict(reranked_hits)
        hits = [_to_hit(item) for item in reranked_hits]
        trace = RetrievalTrace(
            mode=payload.mode,
            normalized_query=payload.query,
            filters=filter_summary,
            query_terms=query_terms,
            recall_summary={
                "keyword_strategy": keyword_strategy,
                "keyword_hit_count": len(keyword_hits),
                "vector_hit_count": 0,
                "merged_candidate_count": len(keyword_hits),
            },
            rerank_summary={
                "strategy": (
                    "postgres_fts_business_rerank"
                    if keyword_strategy == "postgres_fts"
                    else "keyword_business_rerank"
                ),
                "weights": {
                    "lexical": 0.7,
                    "semantic": 0.0,
                    "priority": 0.1,
                    "effective_time": 0.1,
                    "metadata": 0.1,
                },
                "selected_hit_count": len(hits),
                "has_conflict": has_conflict,
                "top_score_delta": _top_score_delta(reranked_hits),
            },
            hit_count=len(hits),
            has_conflict=has_conflict,
            final_hits=_serialize_hits(reranked_hits),
            hit_details=_serialize_hit_details(reranked_hits),
            retrieval_reason="keyword_recall_only",
        )
        return SearchKnowledgeResult(hits=hits, trace=trace)

    if payload.mode == "vector":
        vector_hits = _vector_search(db, tenant_id, payload)
        reranked_hits = _rerank_single_route(vector_hits, route="vector")
        has_conflict = _detect_conflict(reranked_hits)
        hits = [_to_hit(item) for item in reranked_hits]
        trace = RetrievalTrace(
            mode=payload.mode,
            normalized_query=payload.query,
            filters=filter_summary,
            query_terms=query_terms,
            recall_summary={
                "keyword_strategy": keyword_strategy,
                "keyword_hit_count": 0,
                "vector_hit_count": len(vector_hits),
                "merged_candidate_count": len(vector_hits),
            },
            rerank_summary={
                "strategy": "vector_business_rerank",
                "weights": {
                    "lexical": 0.0,
                    "semantic": 0.7,
                    "priority": 0.1,
                    "effective_time": 0.1,
                    "metadata": 0.1,
                },
                "selected_hit_count": len(hits),
                "has_conflict": has_conflict,
                "top_score_delta": _top_score_delta(reranked_hits),
            },
            hit_count=len(hits),
            has_conflict=has_conflict,
            final_hits=_serialize_hits(reranked_hits),
            hit_details=_serialize_hit_details(reranked_hits),
            retrieval_reason="vector_recall_only",
        )
        return SearchKnowledgeResult(hits=hits, trace=trace)

    hybrid_hits, keyword_hits, vector_hits = _hybrid_search(db, tenant_id, payload, query_terms)
    has_conflict = _detect_conflict(hybrid_hits)
    hits = [_to_hit(item) for item in hybrid_hits]
    trace = RetrievalTrace(
        mode=payload.mode,
        normalized_query=payload.query,
        filters=filter_summary,
        query_terms=query_terms,
        recall_summary={
            "keyword_strategy": keyword_strategy,
            "keyword_hit_count": len(keyword_hits),
            "vector_hit_count": len(vector_hits),
            "merged_candidate_count": len(
                {
                    *[str(item.chunk_id) for item in keyword_hits],
                    *[str(item.chunk_id) for item in vector_hits],
                }
            ),
        },
        rerank_summary={
            "strategy": "weighted_hybrid",
            "weights": {
                "lexical": 0.35,
                "semantic": 0.35,
                "priority": 0.1,
                "effective_time": 0.1,
                "metadata": 0.1,
            },
            "selected_hit_count": len(hits),
            "has_conflict": has_conflict,
            "top_score_delta": _top_score_delta(hybrid_hits),
        },
        hit_count=len(hits),
        has_conflict=has_conflict,
        final_hits=_serialize_hits(hybrid_hits),
        hit_details=_serialize_hit_details(hybrid_hits),
        retrieval_reason="hybrid_recall_rule_fusion",
    )
    return SearchKnowledgeResult(hits=hits, trace=trace)


def _base_chunk_query(
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
) -> Select[tuple[KnowledgeChunk, KnowledgeDocument]]:
    effective_at = payload.effective_at or datetime.now(UTC)

    query = (
        select(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .join(KnowledgeVersion, KnowledgeChunk.version_id == KnowledgeVersion.id)
        .where(
            KnowledgeDocument.tenant_id == tenant_id,
            KnowledgeDocument.status == "published",
            KnowledgeVersion.is_active.is_(True),
            or_(
                KnowledgeDocument.effective_from.is_(None),
                KnowledgeDocument.effective_from <= effective_at,
            ),
            or_(
                KnowledgeDocument.effective_to.is_(None),
                KnowledgeDocument.effective_to >= effective_at,
            ),
        )
    )

    if payload.category:
        query = query.where(KnowledgeDocument.category == payload.category)

    return query


def _keyword_search(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
    terms: list[str] | None = None,
) -> list[_ScoredChunk]:
    terms = terms or _build_search_terms(payload.query)
    if _supports_postgres_fts(db):
        return _keyword_search_postgres(db, tenant_id, payload, terms)

    return _keyword_search_fallback(db, tenant_id, payload, terms)


def _keyword_search_fallback(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
    terms: list[str],
) -> list[_ScoredChunk]:
    query = _base_chunk_query(tenant_id, payload)

    if terms:
        query = query.where(
            or_(*[KnowledgeChunk.content.ilike(f"%{term}%") for term in terms])
        )

    rows = db.execute(query).all()
    scored: list[_ScoredChunk] = []

    for chunk, document in rows:
        score, matched_terms, keyword_overlap, exact_bonus = _keyword_score(
            payload.query,
            chunk.content,
            chunk.keywords,
            terms,
        )
        if score <= 0:
            continue
        match_reason: list[str] = []
        if matched_terms:
            match_reason.append(f"关键词命中: {', '.join(matched_terms[:3])}")
        if keyword_overlap:
            match_reason.append(f"知识关键词命中数: {keyword_overlap}")
        if exact_bonus:
            match_reason.append("原始问题全文命中")
        metadata_score, metadata_reason = _metadata_match_score(document, payload)
        if metadata_reason:
            match_reason.extend(metadata_reason)
        scored.append(
            _ScoredChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                version_id=chunk.version_id,
                title=document.title,
                category=document.category,
                content=chunk.content,
                source=document.source,
                updated_at=document.updated_at,
                score=score,
                source_type="keyword",
                priority=document.priority,
                effective_score=_effective_time_score(document, payload),
                metadata_score=metadata_score,
                score_breakdown={
                    "lexical_raw": round(score, 6),
                    "matched_term_count": len(matched_terms),
                    "keyword_overlap_count": keyword_overlap,
                    "exact_match_bonus": exact_bonus,
                    "metadata_match_score": round(metadata_score, 6),
                },
                match_reason=match_reason,
            )
        )

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[: payload.top_k]


def _keyword_search_postgres(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
    terms: list[str],
) -> list[_ScoredChunk]:
    query = _base_chunk_query(tenant_id, payload)
    tsquery_text = _build_postgres_tsquery_text(terms)

    if not tsquery_text:
        return _keyword_search_fallback(db, tenant_id, payload, terms)

    keyword_json_text = cast(KnowledgeChunk.keywords, Text)
    searchable_text = (
        keyword_json_text
        + cast(literal(" "), Text)
        + cast(KnowledgeChunk.content, Text)
    )
    tsquery = func.to_tsquery("simple", tsquery_text)
    tsvector = func.to_tsvector("simple", searchable_text)
    fts_rank = func.ts_rank_cd(tsvector, tsquery)
    ilike_filters = [KnowledgeChunk.content.ilike(f"%{term}%") for term in terms]

    rows = db.execute(
        query.add_columns(fts_rank.label("fts_rank"))
        .where(or_(tsvector.op("@@")(tsquery), *ilike_filters))
        .order_by(fts_rank.desc())
    ).all()

    scored: list[_ScoredChunk] = []
    for chunk, document, rank_value in rows:
        score, matched_terms, keyword_overlap, exact_bonus = _keyword_score(
            payload.query,
            chunk.content,
            chunk.keywords,
            terms,
        )
        fts_rank_value = max(0.0, float(rank_value or 0.0))
        lexical_score = score + fts_rank_value
        if lexical_score <= 0:
            continue

        match_reason: list[str] = []
        if matched_terms:
            match_reason.append(f"关键词命中: {', '.join(matched_terms[:3])}")
        if keyword_overlap:
            match_reason.append(f"知识关键词命中数: {keyword_overlap}")
        if exact_bonus:
            match_reason.append("原始问题全文命中")
        if fts_rank_value > 0:
            match_reason.append(f"PostgreSQL FTS命中: {round(fts_rank_value, 3)}")
        metadata_score, metadata_reason = _metadata_match_score(document, payload)
        if metadata_reason:
            match_reason.extend(metadata_reason)

        scored.append(
            _ScoredChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                version_id=chunk.version_id,
                title=document.title,
                category=document.category,
                content=chunk.content,
                source=document.source,
                updated_at=document.updated_at,
                score=lexical_score,
                source_type="keyword",
                priority=document.priority,
                effective_score=_effective_time_score(document, payload),
                metadata_score=metadata_score,
                score_breakdown={
                    "lexical_raw": round(lexical_score, 6),
                    "fts_rank": round(fts_rank_value, 6),
                    "matched_term_count": len(matched_terms),
                    "keyword_overlap_count": keyword_overlap,
                    "exact_match_bonus": exact_bonus,
                    "metadata_match_score": round(metadata_score, 6),
                },
                match_reason=match_reason,
            )
        )

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[: payload.top_k]


def _vector_search(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
) -> list[_ScoredChunk]:
    query_vector = embed_text(payload.query)
    distance = KnowledgeChunk.embedding.cosine_distance(query_vector)
    query = (
        _base_chunk_query(tenant_id, payload)
        .where(KnowledgeChunk.embedding.is_not(None))
        .add_columns(distance.label("distance"))
        .order_by(distance.asc())
        .limit(payload.top_k)
    )
    rows = db.execute(query).all()

    scored: list[_ScoredChunk] = []
    for chunk, document, chunk_distance in rows:
        score = max(0.0, 1.0 - float(chunk_distance))
        metadata_score, metadata_reason = _metadata_match_score(document, payload)
        scored.append(
            _ScoredChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                version_id=chunk.version_id,
                title=document.title,
                category=document.category,
                content=chunk.content,
                source=document.source,
                updated_at=document.updated_at,
                score=score,
                source_type="vector",
                priority=document.priority,
                effective_score=_effective_time_score(document, payload),
                metadata_score=metadata_score,
                score_breakdown={
                    "semantic_score": round(score, 6),
                    "distance": round(float(chunk_distance), 6),
                    "metadata_match_score": round(metadata_score, 6),
                },
                match_reason=["语义向量匹配", *metadata_reason],
            )
        )

    return scored


def _hybrid_search(
    db: Session,
    tenant_id: UUID,
    payload: RetrievalQueryRequest,
    terms: list[str] | None = None,
) -> tuple[list[_ScoredChunk], list[_ScoredChunk], list[_ScoredChunk]]:
    keyword_hits = _keyword_search(db, tenant_id, payload, terms)
    vector_hits = _vector_search(db, tenant_id, payload)

    keyword_map = {item.chunk_id: item for item in keyword_hits}
    vector_map = {item.chunk_id: item for item in vector_hits}
    combined_ids = list(dict.fromkeys([*keyword_map.keys(), *vector_map.keys()]))

    keyword_scores = _normalize_scores(keyword_hits)
    vector_scores = _normalize_scores(vector_hits)

    merged: list[_ScoredChunk] = []
    for chunk_id in combined_ids:
        keyword_item = keyword_map.get(chunk_id)
        vector_item = vector_map.get(chunk_id)
        base = keyword_item or vector_item
        if base is None:
            continue

        priority_score = _priority_score(base.priority)
        effective_score = base.effective_score
        metadata_score = base.metadata_score
        score = (
            keyword_scores.get(chunk_id, 0.0) * 0.35
            + vector_scores.get(chunk_id, 0.0) * 0.35
            + priority_score * 0.1
            + effective_score * 0.1
            + metadata_score * 0.1
        )
        match_reason = list(
            dict.fromkeys(
                [
                    *(keyword_item.match_reason if keyword_item is not None else []),
                    *(vector_item.match_reason if vector_item is not None else []),
                ]
            )
        )
        merged.append(
            _ScoredChunk(
                chunk_id=base.chunk_id,
                document_id=base.document_id,
                version_id=base.version_id,
                title=base.title,
                category=base.category,
                content=base.content,
                source=base.source,
                updated_at=base.updated_at,
                score=score,
                source_type="hybrid",
                priority=base.priority,
                effective_score=base.effective_score,
                metadata_score=base.metadata_score,
                score_breakdown={
                    "lexical_score": round(keyword_scores.get(chunk_id, 0.0), 6),
                    "semantic_score": round(vector_scores.get(chunk_id, 0.0), 6),
                    "priority_score": round(priority_score, 6),
                    "effective_time_score": round(effective_score, 6),
                    "metadata_score": round(metadata_score, 6),
                    "final_score": round(score, 6),
                    "lexical_weight": 0.35,
                    "semantic_weight": 0.35,
                    "priority_weight": 0.1,
                    "effective_time_weight": 0.1,
                    "metadata_weight": 0.1,
                },
                match_reason=match_reason or ["混合召回融合"],
            )
        )

    merged.sort(key=lambda item: item.score, reverse=True)
    return merged[: payload.top_k], keyword_hits, vector_hits


def _normalize_scores(items: Iterable[_ScoredChunk]) -> dict[UUID, float]:
    item_list = list(items)
    if not item_list:
        return {}

    scores = [item.score for item in item_list]
    max_score = max(scores)
    min_score = min(scores)
    if max_score == min_score:
        return {item.chunk_id: 1.0 for item in item_list}

    return {
        item.chunk_id: (item.score - min_score) / (max_score - min_score)
        for item in item_list
    }


def _top_score_delta(items: list[_ScoredChunk]) -> float:
    if len(items) < 2:
        return 1.0
    return round(abs(items[0].score - items[1].score), 6)


def _detect_conflict(items: list[_ScoredChunk]) -> bool:
    if len(items) < 2:
        return False
    return abs(items[0].score - items[1].score) < RETRIEVAL_CONFLICT_DELTA_THRESHOLD


def _supports_postgres_fts(db: Session) -> bool:
    return bool(db.bind is not None and db.bind.dialect.name == "postgresql")


def _keyword_strategy(db: Session) -> str:
    return "postgres_fts" if _supports_postgres_fts(db) else "rule_keyword_match"


def _build_postgres_tsquery_text(terms: list[str]) -> str:
    sanitized_terms: list[str] = []
    for term in terms:
        sanitized = "".join(
            char for char in term.strip() if char.isalnum() or "\u4e00" <= char <= "\u9fff"
        )
        if sanitized and sanitized not in sanitized_terms:
            sanitized_terms.append(sanitized)

    return " | ".join(sanitized_terms[:8])


def _rerank_single_route(items: list[_ScoredChunk], *, route: SourceType) -> list[_ScoredChunk]:
    base_scores = _normalize_scores(items)
    reranked: list[_ScoredChunk] = []

    for item in items:
        priority_score = _priority_score(item.priority)
        effective_score = item.effective_score
        metadata_score = item.metadata_score
        lexical_component = base_scores.get(item.chunk_id, 0.0) if route == "keyword" else 0.0
        semantic_component = base_scores.get(item.chunk_id, 0.0) if route == "vector" else 0.0
        final_score = (
            lexical_component * (0.7 if route == "keyword" else 0.0)
            + semantic_component * (0.7 if route == "vector" else 0.0)
            + priority_score * 0.1
            + effective_score * 0.1
            + metadata_score * 0.1
        )
        reranked.append(
            _ScoredChunk(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                version_id=item.version_id,
                title=item.title,
                category=item.category,
                content=item.content,
                source=item.source,
                updated_at=item.updated_at,
                score=final_score,
                source_type=item.source_type,
                priority=item.priority,
                effective_score=item.effective_score,
                metadata_score=item.metadata_score,
                score_breakdown={
                    **item.score_breakdown,
                    "lexical_score": round(lexical_component, 6),
                    "semantic_score": round(semantic_component, 6),
                    "priority_score": round(priority_score, 6),
                    "effective_time_score": round(effective_score, 6),
                    "metadata_score": round(metadata_score, 6),
                    "final_score": round(final_score, 6),
                    "lexical_weight": 0.7 if route == "keyword" else 0.0,
                    "semantic_weight": 0.7 if route == "vector" else 0.0,
                    "priority_weight": 0.1,
                    "effective_time_weight": 0.1,
                    "metadata_weight": 0.1,
                },
                match_reason=item.match_reason,
            )
        )

    reranked.sort(key=lambda item: item.score, reverse=True)
    return reranked


def _priority_score(priority: int) -> float:
    clamped = max(0, min(priority, 100))
    return clamped / 100


def _effective_time_score(document: KnowledgeDocument, payload: RetrievalQueryRequest) -> float:
    effective_at = _ensure_utc(payload.effective_at or datetime.now(UTC))

    if document.effective_to is not None:
        effective_to = _ensure_utc(document.effective_to)
        remaining_days = max(
            0.0,
            (effective_to - effective_at).total_seconds() / 86400,
        )
        if remaining_days <= 7:
            return 1.0
        if remaining_days <= 30:
            return 0.9
        return 0.8

    if document.effective_from is not None:
        return 0.85

    return 0.7


def _metadata_match_score(
    document: KnowledgeDocument,
    payload: RetrievalQueryRequest,
) -> tuple[float, list[str]]:
    metadata = dict(document.extra_metadata or {})
    score_parts: list[float] = []
    reasons: list[str] = []

    if payload.knowledge_types:
        knowledge_type = str(
            metadata.get("knowledge_type")
            or _fallback_knowledge_type(document.category)
        ).strip()
        matched = knowledge_type in payload.knowledge_types
        score_parts.append(1.0 if matched else 0.0)
        if matched:
            reasons.append(f"知识类型匹配: {knowledge_type}")

    if payload.domain_candidates:
        domain = str(metadata.get("domain") or "").strip()
        matched = bool(domain) and domain in payload.domain_candidates
        score_parts.append(1.0 if matched else 0.0)
        if matched:
            reasons.append(f"业务域匹配: {domain}")

    if payload.journey_stage:
        journey_stage = str(metadata.get("journey_stage") or "").strip()
        matched = bool(journey_stage) and journey_stage == payload.journey_stage
        score_parts.append(1.0 if matched else 0.0)
        if matched:
            reasons.append(f"阶段匹配: {journey_stage}")

    for key, expected in payload.metadata_filters.items():
        actual = metadata.get(key)
        matched = _metadata_value_matches(actual, expected)
        score_parts.append(1.0 if matched else 0.0)
        if matched:
            reasons.append(f"元数据匹配: {key}")

    if not score_parts:
        return 0.0, []

    return round(sum(score_parts) / len(score_parts), 6), reasons


def _metadata_value_matches(actual: object, expected: object) -> bool:
    if isinstance(actual, list):
        if isinstance(expected, list):
            expected_values = {str(item) for item in expected}
            actual_values = {str(item) for item in actual}
            return bool(actual_values.intersection(expected_values))
        return str(expected) in {str(item) for item in actual}

    if isinstance(expected, list):
        return str(actual) in {str(item) for item in expected}

    return actual == expected


def _fallback_knowledge_type(category: str) -> str:
    if category == "product":
        return "product_spec"
    return category


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _keyword_score(
    query: str,
    content: str,
    chunk_keywords: list[str],
    terms: list[str],
) -> tuple[float, list[str], int, int]:
    lowered_content = content.lower()
    lowered_query = query.lower()
    matched_terms = [term for term in terms if term.lower() in lowered_content]
    overlap = len(matched_terms)
    keyword_overlap = sum(1 for term in terms if term in chunk_keywords)
    exact_bonus = 1 if lowered_query in lowered_content else 0
    score = overlap * 0.6 + keyword_overlap * 0.3 + exact_bonus * 0.5
    return score, matched_terms, keyword_overlap, exact_bonus


def _build_search_terms(query: str) -> list[str]:
    base_terms = _extract_keywords(query, limit=12)
    expanded: list[str] = []

    for term in base_terms:
        if term not in expanded:
            expanded.append(term)

        chinese_only = "".join(char for char in term if "\u4e00" <= char <= "\u9fff")
        if len(chinese_only) >= 4:
            for size in (2, 3):
                for index in range(len(chinese_only) - size + 1):
                    part = chinese_only[index : index + size]
                    if part not in expanded:
                        expanded.append(part)

    return expanded or [query]


def _to_hit(item: _ScoredChunk) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=item.chunk_id,
        document_id=item.document_id,
        version_id=item.version_id,
        title=item.title,
        category=item.category,
        content=item.content,
        score=round(item.score, 4),
        source_type=item.source_type,
        source=item.source,
        updated_at=item.updated_at,
        match_reason=item.match_reason,
    )


def _build_filter_summary(tenant_id: UUID, payload: RetrievalQueryRequest) -> dict[str, object]:
    effective_at = payload.effective_at or datetime.now(UTC)
    return {
        "tenant_id": str(tenant_id),
        "status": "published",
        "effective_at": effective_at.isoformat(),
        "category": payload.category,
        "knowledge_types": payload.knowledge_types,
        "domain_candidates": payload.domain_candidates,
        "journey_stage": payload.journey_stage,
        "metadata_filters": payload.metadata_filters,
        "mode": payload.mode,
        "top_k": payload.top_k,
    }


def _serialize_hits(items: list[_ScoredChunk]) -> list[dict[str, object]]:
    return [
        {
            "chunk_id": str(item.chunk_id),
            "title": item.title,
            "category": item.category,
            "score": round(item.score, 4),
            "source_type": item.source_type,
        }
        for item in items
    ]


def _serialize_hit_details(items: list[_ScoredChunk]) -> list[dict[str, object]]:
    return [
        {
            "chunk_id": str(item.chunk_id),
            "title": item.title,
            "category": item.category,
            "score": round(item.score, 4),
            "source_type": item.source_type,
            "score_breakdown": item.score_breakdown,
            "match_reason": item.match_reason,
        }
        for item in items
    ]
