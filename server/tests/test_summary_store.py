from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.chat import ConversationSummaryRecord, MessageRecord, SessionRecord
from app.schemas.chat import ChatContext, ChatRequest
from app.services.chat_service import _resolve_runtime_context
from app.services.memory.summary_store import refresh_conversation_summary


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            SessionRecord.__table__,
            MessageRecord.__table__,
            ConversationSummaryRecord.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def test_refresh_conversation_summary_creates_summary_for_long_session() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.flush()

    session = SessionRecord(tenant_id=tenant.id, channel="web", status="active")
    db.add(session)
    db.flush()

    messages = [
        ("user", "我要查订单 A123456 的物流"),
        ("assistant", "请稍等，我先帮你确认订单号。"),
        ("user", "订单号就是 A123456"),
        ("assistant", "好的，我继续帮你看。"),
        ("user", "顺便看看什么时候送到"),
        ("assistant", "正在查询预计送达时间。"),
        ("user", "如果今天不到就麻烦了"),
        ("assistant", "我会把最新进度同步给你。"),
    ]
    for index, (role, content) in enumerate(messages, start=1):
        db.add(
            MessageRecord(
                session_id=session.id,
                role=role,
                content=content,
                message_order=index,
            )
        )
    db.flush()

    summary = refresh_conversation_summary(
        db,
        tenant.id,
        session.id,
        state={
            "conversation_stage": "resolving",
            "intent": "sop",
            "scenario": "order_tracking",
            "resolved_facts": {"order_id": "A123456"},
            "missing_slots": [],
        },
    )

    assert summary is not None
    assert summary["last_message_order"] == 4
    assert "order_tracking" in summary["summary_text"]
    assert "A123456" in summary["summary_text"]


def test_resolve_runtime_context_injects_summary_and_keeps_recent_messages() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.flush()

    session = SessionRecord(tenant_id=tenant.id, channel="web", status="active")
    db.add(session)
    db.flush()

    for index in range(1, 11):
        role = "user" if index % 2 == 1 else "assistant"
        content = f"{role}-message-{index}"
        db.add(
            MessageRecord(
                session_id=session.id,
                role=role,
                content=content,
                message_order=index,
            )
        )
    db.flush()

    refresh_conversation_summary(
        db,
        tenant.id,
        session.id,
        state={
            "conversation_stage": "resolving",
            "intent": "sop",
            "scenario": "order_tracking",
            "resolved_facts": {"order_id": "A123456"},
            "missing_slots": [],
        },
    )

    context = _resolve_runtime_context(
        db,
        tenant.id,
        session.id,
        ChatRequest(message="最新进度呢", context=ChatContext()),
    )

    assert context[0].content.startswith("[对话摘要]")
    assert [item.content for item in context[1:]] == [
        "user-message-7",
        "assistant-message-8",
        "user-message-9",
        "assistant-message-10",
    ]
