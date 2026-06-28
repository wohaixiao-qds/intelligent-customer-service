from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

RetrievalMode = Literal["keyword", "vector", "hybrid"]


class RetrievalQueryRequest(BaseModel):
    query: str = Field(min_length=1)
    mode: RetrievalMode = "hybrid"
    top_k: int = Field(default=5, ge=1, le=10)
    category: str | None = None
    knowledge_types: list[str] = Field(default_factory=list)
    domain_candidates: list[str] = Field(default_factory=list)
    journey_stage: str | None = None
    metadata_filters: dict[str, Any] = Field(default_factory=dict)
    effective_at: datetime | None = None


class RetrievalHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    version_id: UUID
    title: str
    category: str
    content: str
    score: float
    source_type: RetrievalMode
    source: str
    updated_at: datetime
    match_reason: list[str] = Field(default_factory=list)


class RetrievalResult(BaseModel):
    mode: RetrievalMode
    normalized_query: str
    intent: str
    category_hint: str | None = None
    hits: list[RetrievalHit]


class RetrievalTrace(BaseModel):
    mode: RetrievalMode
    normalized_query: str
    filters: dict[str, Any]
    query_terms: list[str] = Field(default_factory=list)
    recall_summary: dict[str, Any] = Field(default_factory=dict)
    rerank_summary: dict[str, Any] = Field(default_factory=dict)
    hit_count: int = 0
    has_conflict: bool = False
    final_hits: list[dict[str, Any]] = Field(default_factory=list)
    hit_details: list[dict[str, Any]] = Field(default_factory=list)
    retrieval_reason: str
