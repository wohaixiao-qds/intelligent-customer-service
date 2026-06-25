from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class SessionRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "session"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="CASCADE"))
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    channel: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="active")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)

    messages: Mapped[list[MessageRecord]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="MessageRecord.message_order",
    )
    retrieval_logs: Mapped[list[RetrievalLog]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    response_logs: Mapped[list[ResponseLog]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    trace_nodes: Mapped[list[TraceNodeLog]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="TraceNodeLog.created_at",
    )
    conversation_state: Mapped[ConversationStateRecord | None] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        uselist=False,
    )
    conversation_summary: Mapped[ConversationSummaryRecord | None] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        uselist=False,
    )
    feedback_items: Mapped[list[FeedbackRecord]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="FeedbackRecord.created_at",
    )


class MessageRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "message"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    message_order: Mapped[int] = mapped_column(Integer)
    extra_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[SessionRecord] = relationship(back_populates="messages")


class RetrievalLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "retrieval_log"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    query: Mapped[str] = mapped_column(Text)
    normalized_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    intent: Mapped[str] = mapped_column(String(32))
    filters: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    extra_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    retrieval_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    retrieval_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[SessionRecord] = relationship(back_populates="retrieval_logs")
    chunks: Mapped[list[RetrievalLogChunk]] = relationship(
        back_populates="retrieval_log",
        cascade="all, delete-orphan",
    )


class RetrievalLogChunk(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "retrieval_log_chunk"

    retrieval_log_id: Mapped[UUID] = mapped_column(
        ForeignKey("retrieval_log.id", ondelete="CASCADE")
    )
    chunk_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_chunk.id", ondelete="CASCADE"))
    rank: Mapped[int] = mapped_column(Integer)
    score: Mapped[Decimal] = mapped_column(Numeric(8, 6))
    source_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    retrieval_log: Mapped[RetrievalLog] = relationship(back_populates="chunks")


class ResponseLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "response_log"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    draft_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_answer: Mapped[str] = mapped_column(Text)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    action: Mapped[str] = mapped_column(String(16))
    risk_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    risk_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    suggested_next_action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    extra_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[SessionRecord] = relationship(back_populates="response_logs")
    citations: Mapped[list[ResponseCitation]] = relationship(
        back_populates="response_log",
        cascade="all, delete-orphan",
    )
    tool_calls: Mapped[list[ToolCallLog]] = relationship(
        back_populates="response_log",
        cascade="all, delete-orphan",
    )
    feedback_items: Mapped[list[FeedbackRecord]] = relationship(
        back_populates="response_log",
        cascade="all, delete-orphan",
        order_by="FeedbackRecord.created_at",
    )


class ResponseCitation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "response_citation"

    response_log_id: Mapped[UUID] = mapped_column(
        ForeignKey("response_log.id", ondelete="CASCADE")
    )
    chunk_id: Mapped[UUID] = mapped_column(ForeignKey("knowledge_chunk.id", ondelete="CASCADE"))
    citation_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    response_log: Mapped[ResponseLog] = relationship(back_populates="citations")


class TraceNodeLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "trace_node_log"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    node_name: Mapped[str] = mapped_column(String(64))
    input_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    output_summary: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16))
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[SessionRecord] = relationship(back_populates="trace_nodes")


class ToolCallLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "tool_call_log"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    response_log_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("response_log.id", ondelete="CASCADE"),
        nullable=True,
    )
    tool_name: Mapped[str] = mapped_column(String(64))
    arguments: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    result_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    result_payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    iteration_index: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    response_log: Mapped[ResponseLog | None] = relationship(back_populates="tool_calls")


class FeedbackRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "feedback"

    session_id: Mapped[UUID] = mapped_column(ForeignKey("session.id", ondelete="CASCADE"))
    response_log_id: Mapped[UUID] = mapped_column(ForeignKey("response_log.id", ondelete="CASCADE"))
    feedback_type: Mapped[str] = mapped_column(String(16))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    session: Mapped[SessionRecord] = relationship(back_populates="feedback_items")
    response_log: Mapped[ResponseLog] = relationship(back_populates="feedback_items")


class ConversationStateRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "conversation_state"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="CASCADE"))
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("session.id", ondelete="CASCADE"),
        unique=True,
    )
    conversation_stage: Mapped[str] = mapped_column(String(24), default="new")
    intent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    scenario: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolved_facts: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    slots: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    missing_slots: Mapped[list[str]] = mapped_column(JSON, default=list)
    last_decision: Mapped[str | None] = mapped_column(String(24), nullable=True)
    last_tool_results: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    extra_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)

    session: Mapped[SessionRecord] = relationship(back_populates="conversation_state")


class ConversationSummaryRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "conversation_summary"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="CASCADE"))
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("session.id", ondelete="CASCADE"),
        unique=True,
    )
    summary_text: Mapped[str] = mapped_column(Text)
    summary_metadata: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    source_message_count: Mapped[int] = mapped_column(Integer, default=0)
    last_message_order: Mapped[int] = mapped_column(Integer, default=0)
    summary_version: Mapped[int] = mapped_column(Integer, default=1)

    session: Mapped[SessionRecord] = relationship(back_populates="conversation_summary")
