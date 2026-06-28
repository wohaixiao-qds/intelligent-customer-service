from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.auth import AppUser, Tenant
from app.models.base import Base
from app.models.chat import (
    ConversationSummaryRecord,
    ConversationStateRecord,
    MessageRecord,
    ResponseLog,
    RetrievalLog,
    RetrievalLogChunk,
    SessionRecord,
    ToolCallLog,
    TraceNodeLog,
)
from app.models.ticket import SupportTicket, TicketActivity
from app.schemas.chat import ChatRequest
from app.services.agents import llm_router as llm_router_module
from app.services import chat_service


def _make_test_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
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


def test_execute_chat_persists_after_sales_router_and_prompt_metadata() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    class _FakeLLMResponse:
        def __init__(self, output_text: str) -> None:
            self.output_text = output_text

    class _FakeLLMGateway:
        def __init__(self, outputs: list[str]) -> None:
            self.outputs = outputs
            self.index = 0

        def generate(self, request):  # noqa: ANN001
            output = self.outputs[min(self.index, len(self.outputs) - 1)]
            self.index += 1
            return _FakeLLMResponse(output)

    from app.core import config as config_module

    original_enabled = config_module.settings.llm_router_enabled
    original_gateway = llm_router_module.get_model_gateway
    config_module.settings.llm_router_enabled = True
    llm_router_module.get_model_gateway = lambda: _FakeLLMGateway(
        [
            '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.9,"reason":"domain after_sales"}',
            '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.58,"reason":"subrouter after_sales_apply"}',
        ]
    )
    try:
        response = chat_service.execute_chat(
            db,
            tenant.id,
            ChatRequest(message="订单 A123456 我要申请换货"),
        )
    finally:
        config_module.settings.llm_router_enabled = original_enabled
        llm_router_module.get_model_gateway = original_gateway

    response_log = db.query(ResponseLog).order_by(ResponseLog.created_at.asc()).first()
    conversation_state = db.query(ConversationStateRecord).first()
    trace_nodes = db.query(TraceNodeLog).order_by(TraceNodeLog.created_at.asc()).all()

    assert response.action == "clarify"
    assert response_log is not None
    assert response_log.extra_metadata["scenario"] == "after_sales_apply"
    assert response_log.extra_metadata["route_source"] == "llm_primary"
    assert response_log.extra_metadata["route_stage"] == "domain_then_after_sales_router_llm"
    assert response_log.extra_metadata["router_policy"]["domain"] == "after_sales"
    assert "recovery_path" in response_log.extra_metadata
    assert "domain_router_llm" in response_log.extra_metadata["prompt_versions"]
    assert "after_sales_router_llm" in response_log.extra_metadata["prompt_versions"]

    assert conversation_state is not None
    assert conversation_state.extra_metadata["selected_skill"] == "after_sales"
    assert conversation_state.extra_metadata["route_source"] == "llm_primary"
    assert conversation_state.extra_metadata["route_stage"] == "domain_then_after_sales_router_llm"
    assert conversation_state.extra_metadata["policy_version"]
    assert "domain_router_llm" in conversation_state.extra_metadata["prompt_versions"]
    assert "after_sales_router_llm" in conversation_state.extra_metadata["prompt_versions"]

    router_trace = next(node for node in trace_nodes if node.node_name == "router")
    assert router_trace.output_summary["router_policy"]["domain"] == "after_sales"
    assert router_trace.output_summary["route_source"] == "llm_primary"
    assert router_trace.output_summary["route_stage"] == "domain_then_after_sales_router_llm"
