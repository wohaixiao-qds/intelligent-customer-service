from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

TicketStatus = Literal["open", "assigned", "pending_customer", "resolved", "closed"]
TicketPriority = Literal["low", "normal", "high", "urgent"]


class TicketCreateRequest(BaseModel):
    session_id: UUID
    subject: str = Field(min_length=2, max_length=255)
    summary: str | None = None
    priority: TicketPriority = "normal"
    queue_name: str = Field(default="general_support", min_length=2, max_length=64)
    handoff_reason: str | None = None


class TicketAssignRequest(BaseModel):
    assigned_user_id: UUID
    note: str | None = None


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatus
    note: str | None = None


class TicketActivityItem(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    activity_type: str
    note: str | None
    details: dict[str, object]
    created_at: datetime


class TicketSummary(BaseModel):
    id: UUID
    session_id: UUID
    subject: str
    status: str
    priority: str
    queue_name: str
    assigned_user_id: UUID | None
    handoff_reason: str | None
    latest_customer_message: str | None
    updated_at: datetime


class TicketDetail(TicketSummary):
    summary: str | None
    source: str
    extra_metadata: dict[str, object]
    created_at: datetime
    activities: list[TicketActivityItem]


class TicketListPayload(BaseModel):
    items: list[TicketSummary]


class HandoffEvidenceItem(BaseModel):
    title: str
    category: str | None = None
    score: float | None = None


class HandoffToolCallItem(BaseModel):
    tool_name: str
    status: str | None = None
    summary: str | None = None


class HandoffPayload(BaseModel):
    summary: str
    scenario: str | None = None
    conversation_stage: str | None = None
    handoff_reason: str | None = None
    customer_message: str
    draft_answer: str | None = None
    risk_level: str | None = None
    risk_tags: list[str] = Field(default_factory=list)
    resolved_facts: dict[str, object] = Field(default_factory=dict)
    missing_slots: list[str] = Field(default_factory=list)
    evidence: list[HandoffEvidenceItem] = Field(default_factory=list)
    tool_calls: list[HandoffToolCallItem] = Field(default_factory=list)


class TicketHandoffSummary(BaseModel):
    ticket_id: UUID
    status: str
    priority: str
    handoff_reason: str | None = None
    handoff_payload: HandoffPayload | None = None
