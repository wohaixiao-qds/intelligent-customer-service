from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import AppUser, Tenant
from app.models.base import Base
from app.models.chat import (
    ConversationStateRecord,
    ConversationSummaryRecord,
    MessageRecord,
    ResponseCitation,
    ResponseLog,
    RetrievalLog,
    RetrievalLogChunk,
    SessionRecord,
    ToolCallLog,
    TraceNodeLog,
)
from app.models.ticket import SupportTicket, TicketActivity
from app.schemas.chat import ChatRequest
from app.services import chat_service


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            AppUser.__table__,
            SessionRecord.__table__,
            MessageRecord.__table__,
            RetrievalLog.__table__,
            RetrievalLogChunk.__table__,
            ResponseLog.__table__,
            ResponseCitation.__table__,
            ToolCallLog.__table__,
            TraceNodeLog.__table__,
            ConversationStateRecord.__table__,
            ConversationSummaryRecord.__table__,
            SupportTicket.__table__,
            TicketActivity.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def test_execute_chat_returns_handoff_response_when_runtime_fails(monkeypatch) -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    def raise_runtime_error(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("boom")

    monkeypatch.setattr(chat_service, "run_chat_workflow", raise_runtime_error)

    response = chat_service.execute_chat(
        db,
        tenant.id,
        ChatRequest(message="我要投诉你们并要求赔偿"),
    )

    session = db.query(SessionRecord).first()
    messages = db.query(MessageRecord).order_by(MessageRecord.message_order.asc()).all()
    responses = db.query(ResponseLog).order_by(ResponseLog.created_at.asc()).all()
    traces = db.query(TraceNodeLog).all()
    tickets = db.query(SupportTicket).all()

    assert response.action == "handoff"
    assert "转人工" in response.answer
    assert response.handoff_ticket is not None
    assert session is not None
    assert session.status == "handoff_pending"
    assert [message.role for message in messages] == ["user", "assistant"]
    assert responses[0].action == "handoff"
    assert responses[0].extra_metadata["runtime_error"] == "RuntimeError"
    assert responses[0].extra_metadata["handoff_payload"]["risk_tags"] == ["runtime_failure"]
    assert traces[0].node_name == "runtime_failure"
    assert tickets[0].source == "chat"


def test_execute_chat_creates_support_ticket_for_complaint_handoff() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    response = chat_service.execute_chat(
        db,
        tenant.id,
        ChatRequest(message="我要投诉你们并要求赔偿"),
    )

    session = db.query(SessionRecord).first()
    state = db.query(ConversationStateRecord).first()
    responses = db.query(ResponseLog).order_by(ResponseLog.created_at.asc()).all()
    tickets = db.query(SupportTicket).order_by(SupportTicket.created_at.asc()).all()

    assert response.action == "handoff"
    assert response.handoff_ticket is not None
    assert response.handoff_payload is not None
    assert response.handoff_payload.scenario == "complaint_escalation"
    assert session is not None
    assert session.status == "handoff_pending"
    assert state is not None
    assert state.scenario == "complaint_escalation"
    assert responses[0].action == "handoff"
    assert responses[0].extra_metadata["scenario"] == "complaint_escalation"
    assert len(tickets) == 1
    assert tickets[0].session_id == session.id
    assert tickets[0].handoff_reason == "投诉升级场景优先转人工处理。"
