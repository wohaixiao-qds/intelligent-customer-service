from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.ticket import HandoffPayload, TicketHandoffSummary
from app.services.confidence import ConfidenceLevel


class ChatContextMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatContext(BaseModel):
    recent_messages: list[ChatContextMessage] = Field(default_factory=list)


class ChatRequest(BaseModel):
    session_id: UUID | None = None
    user_id: str | None = None
    channel: str = "web"
    message: str = Field(min_length=1)
    context: ChatContext = Field(default_factory=ChatContext)


class CitationItem(BaseModel):
    document_id: UUID
    chunk_id: UUID
    title: str
    category: str
    match_reason: list[str] = Field(default_factory=list)


class TraceSummary(BaseModel):
    intent: str
    retrieval_confidence: float
    confidence_level: ConfidenceLevel
    hit_count: int
    has_conflict: bool = False
    risk_level: str


class ChatResponsePayload(BaseModel):
    session_id: UUID | None = None
    response_log_id: UUID | None = None
    answer: str
    confidence: float
    action: Literal["reply", "clarify", "handoff"]
    citations: list[CitationItem]
    trace_summary: TraceSummary
    handoff_reason: str | None = None
    handoff_payload: HandoffPayload | None = None
    handoff_ticket: TicketHandoffSummary | None = None
    created_at: datetime


class ChatMessageItem(BaseModel):
    id: UUID
    role: str
    content: str
    created_at: datetime


class ChatSessionDetailPayload(BaseModel):
    session_id: UUID
    status: str
    channel: str
    user_id: str | None
    messages: list[ChatMessageItem]


class ChatSessionSummaryItem(BaseModel):
    session_id: UUID
    status: str
    channel: str
    user_id: str | None
    summary: str | None
    message_count: int
    created_at: datetime
    updated_at: datetime


class ChatSessionListPayload(BaseModel):
    items: list[ChatSessionSummaryItem]


class ChatSessionStatePayload(BaseModel):
    session_id: UUID
    conversation_stage: str
    intent: str | None
    scenario: str | None
    resolved_facts: dict[str, object]
    slots: dict[str, object]
    missing_slots: list[str]
    last_decision: str | None
    last_tool_results: list[dict[str, object]]
    extra_metadata: dict[str, object]
