from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.ticket import HandoffPayload
from app.services.confidence import ConfidenceLevel


class TraceRetrievalHit(BaseModel):
    chunk_id: UUID
    title: str
    category: str | None = None
    score: float
    source_type: str | None
    match_reason: list[str] = Field(default_factory=list)
    score_breakdown: dict[str, Any] = Field(default_factory=dict)


class TraceRetrievalDetail(BaseModel):
    confidence: float
    confidence_level: ConfidenceLevel = "low"
    normalized_query: str | None = None
    filters: dict[str, Any] = Field(default_factory=dict)
    recall_summary: dict[str, Any] = Field(default_factory=dict)
    rerank_summary: dict[str, Any] = Field(default_factory=dict)
    retrieval_reason: str | None = None
    hit_count: int = 0
    has_conflict: bool = False
    final_action: str | None = None
    hits: list[TraceRetrievalHit]


class TraceResponseDetail(BaseModel):
    confidence: float
    confidence_level: ConfidenceLevel = "low"
    action: str | None
    risk_level: str | None
    risk_tags: list[str]
    draft_answer: str | None
    final_answer: str | None
    suggested_next_action: str | None
    scenario: str | None = None
    decision_reason: str | None = None
    evidence_status: str | None = None
    handoff_reason: str | None = None
    handoff_payload: HandoffPayload | None = None


class TraceToolCallItem(BaseModel):
    tool_name: str
    result_status: str | None
    error_code: str | None


class TraceNodeItem(BaseModel):
    node_name: str
    status: str
    duration_ms: int | None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    created_at: datetime


class TraceDetailPayload(BaseModel):
    session_id: UUID
    response_log_id: UUID | None = None
    query: str | None
    intent: str | None
    retrieval: TraceRetrievalDetail
    response: TraceResponseDetail
    tool_calls: list[TraceToolCallItem]
    nodes: list[TraceNodeItem]
