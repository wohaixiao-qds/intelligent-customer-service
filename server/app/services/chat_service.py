from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.chat import (
    ConversationStateRecord,
    MessageRecord,
    ResponseCitation,
    ResponseLog,
    RetrievalLog,
    RetrievalLogChunk,
    SessionRecord,
    ToolCallLog,
    TraceNodeLog,
)
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.policies.rules import AGENT_POLICY_VERSION
from app.prompts.registry import DEFAULT_PROMPT_VERSION
from app.schemas.chat import (
    ChatContext,
    ChatContextMessage,
    ChatMessageItem,
    ChatRequest,
    ChatResponsePayload,
    ChatSessionDetailPayload,
    ChatSessionListPayload,
    ChatSessionStatePayload,
    ChatSessionSummaryItem,
    TraceSummary,
)
from app.schemas.ticket import HandoffPayload, TicketHandoffSummary
from app.schemas.trace import (
    TraceDetailPayload,
    TraceNodeItem,
    TraceResponseDetail,
    TraceRetrievalDetail,
    TraceRetrievalHit,
    TraceToolCallItem,
)
from app.services.agent_workflow import (
    WorkflowRunResult,
    run_chat_workflow,
    stream_chat_workflow,
)
from app.services.confidence import classify_confidence
from app.services.memory.state_store import (
    load_conversation_state,
    upsert_conversation_state,
)
from app.services.memory.summary_store import (
    build_summary_context_message,
    load_conversation_summary,
    refresh_conversation_summary,
)
from app.services.ticket_service import create_or_get_handoff_ticket


def execute_chat(db: Session, tenant_id: UUID, payload: ChatRequest) -> ChatResponsePayload:
    session = _get_or_create_session(db, tenant_id, payload)
    runtime_context = _resolve_runtime_context(db, tenant_id, session.id, payload)
    request = payload.model_copy(
        update={
            "session_id": session.id,
            "context": ChatContext(recent_messages=runtime_context),
        }
    )
    persisted_state = load_conversation_state(db, tenant_id, session.id)

    user_order = _next_message_order(db, session.id)
    db.add(
        MessageRecord(
            session_id=session.id,
            role="user",
            content=request.message,
            message_order=user_order,
        )
    )
    db.commit()

    try:
        workflow_result = run_chat_workflow(
            db,
            tenant_id,
            request,
            persisted_state=persisted_state,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        return _persist_runtime_failure(
            db,
            tenant_id,
            session,
            request,
            user_order + 1,
            error=exc,
            persisted_state=persisted_state,
        )

    try:
        handoff_ticket = _persist_workflow_result(
            db,
            tenant_id,
            session,
            request,
            workflow_result,
            user_order + 1,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        return _persist_runtime_failure(
            db,
            tenant_id,
            session,
            request,
            user_order + 1,
            error=exc,
            persisted_state=workflow_result.state_snapshot,
        )

    response = workflow_result.response.model_copy(
        update={
            "session_id": session.id,
            "handoff_ticket": handoff_ticket,
        }
    )
    return response


def stream_chat(db: Session, tenant_id: UUID, payload: ChatRequest):
    """Yield SSE-formatted events (``data: {json}\\n\\n``) for one chat turn.

    Same persistence semantics as execute_chat: user message persisted up front,
    result + state persisted on completion. Streams node progress + the final
    answer token-by-token (real LLM streaming when synthesize is on).
    """
    session = _get_or_create_session(db, tenant_id, payload)
    runtime_context = _resolve_runtime_context(db, tenant_id, session.id, payload)
    request = payload.model_copy(
        update={
            "session_id": session.id,
            "context": ChatContext(recent_messages=runtime_context),
        }
    )
    persisted_state = load_conversation_state(db, tenant_id, session.id)
    user_order = _next_message_order(db, session.id)
    db.add(
        MessageRecord(
            session_id=session.id,
            role="user",
            content=request.message,
            message_order=user_order,
        )
    )
    db.commit()

    def _sse(event: dict[str, object]) -> str:
        return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    workflow_result: WorkflowRunResult | None = None
    try:
        for event in stream_chat_workflow(
            db, tenant_id, request, persisted_state=persisted_state
        ):
            if event["type"] == "done":
                workflow_result = event["result"]  # type: ignore[assignment]
                continue
            yield _sse(event)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        failure = _persist_runtime_failure(
            db,
            tenant_id,
            session,
            request,
            user_order + 1,
            error=exc,
            persisted_state=persisted_state,
        )
        yield _sse(
            {
                "type": "error",
                "message": "runtime failure",
                "action": failure.action,
            }
        )
        return

    if workflow_result is None:
        yield _sse({"type": "error", "message": "no result produced"})
        return

    try:
        handoff_ticket = _persist_workflow_result(
            db,
            tenant_id,
            session,
            request,
            workflow_result,
            user_order + 1,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        failure = _persist_runtime_failure(
            db,
            tenant_id,
            session,
            request,
            user_order + 1,
            error=exc,
            persisted_state=workflow_result.state_snapshot,
        )
        yield _sse(
            {
                "type": "error",
                "message": "persist failure",
                "action": failure.action,
            }
        )
        return

    response = workflow_result.response.model_copy(
        update={"session_id": session.id, "handoff_ticket": handoff_ticket}
    )
    yield _sse({"type": "done", "data": response.model_dump(mode="json")})


def get_session_detail(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
) -> ChatSessionDetailPayload | None:
    session = db.scalars(
        select(SessionRecord).where(
            SessionRecord.id == session_id,
            SessionRecord.tenant_id == tenant_id,
        )
    ).first()
    if session is None:
        return None

    message_query = (
        select(MessageRecord)
        .where(MessageRecord.session_id == session_id)
        .order_by(MessageRecord.message_order.asc())
    )
    messages = db.scalars(message_query).all()
    return ChatSessionDetailPayload(
        session_id=session.id,
        status=session.status,
        channel=session.channel,
        user_id=session.user_id,
        messages=[
            ChatMessageItem(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )


def list_session_summaries(
    db: Session,
    tenant_id: UUID,
    *,
    actor_user_id: UUID | None = None,
    limit: int = 20,
) -> ChatSessionListPayload:
    message_count = (
        select(func.count(MessageRecord.id))
        .where(MessageRecord.session_id == SessionRecord.id)
        .scalar_subquery()
    )
    statement = (
        select(SessionRecord, message_count.label("message_count"))
        .where(SessionRecord.tenant_id == tenant_id)
        .order_by(SessionRecord.updated_at.desc())
        .limit(limit)
    )

    if actor_user_id is not None:
        actor_user_id_text = str(actor_user_id)
        statement = statement.where(
            or_(
                SessionRecord.user_id == actor_user_id_text,
                SessionRecord.user_id.is_(None),
            )
        )

    rows = db.execute(statement).all()
    return ChatSessionListPayload(
        items=[
            ChatSessionSummaryItem(
                session_id=session.id,
                status=session.status,
                channel=session.channel,
                user_id=session.user_id,
                summary=session.summary,
                message_count=int(count or 0),
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
            for session, count in rows
        ]
    )


def get_trace_detail(db: Session, tenant_id: UUID, session_id: UUID) -> TraceDetailPayload | None:
    session = db.scalars(
        select(SessionRecord).where(
            SessionRecord.id == session_id,
            SessionRecord.tenant_id == tenant_id,
        )
    ).first()
    if session is None:
        return None

    retrieval_log = db.scalars(
        select(RetrievalLog)
        .where(RetrievalLog.session_id == session_id)
        .order_by(RetrievalLog.created_at.desc())
    ).first()
    response_log = db.scalars(
        select(ResponseLog)
        .where(ResponseLog.session_id == session_id)
        .order_by(ResponseLog.created_at.desc())
    ).first()
    trace_nodes = db.scalars(
        select(TraceNodeLog)
        .where(TraceNodeLog.session_id == session_id)
        .order_by(TraceNodeLog.created_at.desc())
        .limit(8)
    ).all()
    tool_call_logs = []
    if response_log is not None:
        tool_call_logs = db.scalars(
            select(ToolCallLog)
            .where(ToolCallLog.response_log_id == response_log.id)
            .order_by(ToolCallLog.created_at.asc())
        ).all()

    retrieval_hits: list[TraceRetrievalHit] = []
    retrieval_filters: dict[str, object] = {}
    retrieval_recall_summary: dict[str, object] = {}
    retrieval_rerank_summary: dict[str, object] = {}
    retrieval_hit_count = 0
    retrieval_has_conflict = False
    retrieval_reason: str | None = None
    normalized_query: str | None = None
    retrieval_final_action: str | None = None
    retrieval_confidence_level = "low"
    if retrieval_log is not None:
        retrieval_extra = dict(retrieval_log.extra_metadata or {})
        retrieval_filters = dict(retrieval_log.filters or {})
        retrieval_recall_summary = dict(retrieval_extra.get("recall_summary") or {})
        retrieval_rerank_summary = dict(retrieval_extra.get("rerank_summary") or {})
        retrieval_hit_count = int(retrieval_extra.get("hit_count") or 0)
        retrieval_has_conflict = bool(retrieval_extra.get("has_conflict") or False)
        retrieval_reason = retrieval_log.retrieval_reason
        normalized_query = retrieval_log.normalized_query
        retrieval_final_action = (
            str(retrieval_extra.get("final_action"))
            if retrieval_extra.get("final_action") is not None
            else None
        )
        retrieval_confidence_level = classify_confidence(
            float(retrieval_log.retrieval_confidence or 0)
        )
        hit_detail_map = {
            str(item.get("chunk_id")): item
            for item in list(retrieval_extra.get("hit_details") or [])
            if item.get("chunk_id") is not None
        }
        rows = db.execute(
            select(
                RetrievalLogChunk,
                KnowledgeChunk,
                KnowledgeDocument,
            )
            .join(KnowledgeChunk, RetrievalLogChunk.chunk_id == KnowledgeChunk.id)
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(RetrievalLogChunk.retrieval_log_id == retrieval_log.id)
            .order_by(RetrievalLogChunk.rank.asc())
        ).all()
        retrieval_hits = [
            TraceRetrievalHit(
                chunk_id=chunk.id,
                title=document.title,
                category=document.category,
                score=float(log_chunk.score),
                source_type=log_chunk.source_type,
                match_reason=list(
                    (hit_detail_map.get(str(chunk.id), {}) or {}).get("match_reason") or []
                ),
                score_breakdown=dict(
                    (hit_detail_map.get(str(chunk.id), {}) or {}).get("score_breakdown") or {}
                ),
            )
            for log_chunk, chunk, document in rows
        ]

    return TraceDetailPayload(
        session_id=session.id,
        response_log_id=response_log.id if response_log else None,
        query=retrieval_log.query if retrieval_log else None,
        intent=retrieval_log.intent if retrieval_log else None,
        retrieval=TraceRetrievalDetail(
            confidence=float(retrieval_log.retrieval_confidence or 0) if retrieval_log else 0.0,
            confidence_level=retrieval_confidence_level,
            normalized_query=normalized_query,
            filters=retrieval_filters,
            recall_summary=retrieval_recall_summary,
            rerank_summary=retrieval_rerank_summary,
            retrieval_reason=retrieval_reason,
            hit_count=retrieval_hit_count or len(retrieval_hits),
            has_conflict=retrieval_has_conflict,
            final_action=retrieval_final_action,
            hits=retrieval_hits,
        ),
        response=TraceResponseDetail(
            confidence=float(response_log.confidence or 0) if response_log else 0.0,
            confidence_level=(
                str((response_log.extra_metadata or {}).get("confidence_level"))
                if response_log
                and (response_log.extra_metadata or {}).get("confidence_level") is not None
                else "low"
            ),
            action=response_log.action if response_log else None,
            risk_level=response_log.risk_level if response_log else None,
            risk_tags=response_log.risk_tags if response_log else [],
            draft_answer=response_log.draft_answer if response_log else None,
            final_answer=response_log.final_answer if response_log else None,
            suggested_next_action=response_log.suggested_next_action if response_log else None,
            scenario=(
                str((response_log.extra_metadata or {}).get("scenario"))
                if response_log and (response_log.extra_metadata or {}).get("scenario") is not None
                else None
            ),
            decision_reason=(
                str((response_log.extra_metadata or {}).get("decision_reason"))
                if response_log
                and (response_log.extra_metadata or {}).get("decision_reason") is not None
                else None
            ),
            evidence_status=(
                str((response_log.extra_metadata or {}).get("evidence_status"))
                if response_log
                and (response_log.extra_metadata or {}).get("evidence_status") is not None
                else None
            ),
            handoff_reason=(
                str((response_log.extra_metadata or {}).get("handoff_reason"))
                if response_log
                and (response_log.extra_metadata or {}).get("handoff_reason") is not None
                else None
            ),
            handoff_payload=(
                HandoffPayload.model_validate(
                    (response_log.extra_metadata or {}).get("handoff_payload")
                )
                if response_log
                and (response_log.extra_metadata or {}).get("handoff_payload") is not None
                else None
            ),
        ),
        tool_calls=[
            TraceToolCallItem(
                tool_name=item.tool_name,
                result_status=item.result_status,
                error_code=item.error_code,
            )
            for item in tool_call_logs
        ],
        nodes=[
            TraceNodeItem(
                node_name=node.node_name,
                status=node.status,
                duration_ms=node.duration_ms,
                input_summary=node.input_summary,
                output_summary=node.output_summary,
                created_at=node.created_at,
            )
            for node in reversed(trace_nodes)
        ],
    )


def get_session_state_detail(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
) -> ChatSessionStatePayload | None:
    record = db.scalars(
        select(ConversationStateRecord).where(
            ConversationStateRecord.session_id == session_id,
            ConversationStateRecord.tenant_id == tenant_id,
        )
    ).first()
    if record is None:
        return None

    return ChatSessionStatePayload(
        session_id=session_id,
        conversation_stage=record.conversation_stage,
        intent=record.intent,
        scenario=record.scenario,
        resolved_facts=dict(record.resolved_facts or {}),
        slots=dict(record.slots or {}),
        missing_slots=list(record.missing_slots or []),
        last_decision=record.last_decision,
        last_tool_results=list(record.last_tool_results or []),
        extra_metadata=dict(record.extra_metadata or {}),
    )


def _get_or_create_session(db: Session, tenant_id: UUID, payload: ChatRequest) -> SessionRecord:
    if payload.session_id is not None:
        existing = db.scalars(
            select(SessionRecord).where(
                SessionRecord.id == payload.session_id,
                SessionRecord.tenant_id == tenant_id,
            )
        ).first()
        if existing is not None:
            existing.updated_at = datetime.now(UTC)
            if payload.user_id and not existing.user_id:
                existing.user_id = payload.user_id
            return existing

    session = SessionRecord(
        tenant_id=tenant_id,
        user_id=payload.user_id,
        channel=payload.channel,
        status="active",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def _next_message_order(db: Session, session_id: UUID) -> int:
    current_max = db.scalar(
        select(func.max(MessageRecord.message_order)).where(MessageRecord.session_id == session_id)
    )
    return int(current_max or 0) + 1


def _resolve_runtime_context(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
    payload: ChatRequest,
) -> list[ChatContextMessage]:
    if payload.context.recent_messages:
        return payload.context.recent_messages[-6:]

    summary = load_conversation_summary(db, tenant_id, session_id)
    rows = db.scalars(
        select(MessageRecord)
        .where(MessageRecord.session_id == session_id)
        .where(
            MessageRecord.message_order
            > int(summary["last_message_order"] if summary is not None else 0)
        )
        .order_by(MessageRecord.message_order.desc())
        .limit(6 if summary is None else 5)
    ).all()
    recent_messages = [
        ChatContextMessage(role=row.role, content=row.content)
        for row in reversed(rows)
    ]
    if summary is None:
        return recent_messages

    return [build_summary_context_message(summary), *recent_messages]


def _persist_workflow_result(
    db: Session,
    tenant_id: UUID,
    session: SessionRecord,
    request: ChatRequest,
    result: WorkflowRunResult,
    assistant_order: int,
) -> TicketHandoffSummary | None:
    retrieval_trace = (
        result.retrieval_trace.model_dump()
        if hasattr(result.retrieval_trace, "model_dump")
        else dict(result.retrieval_trace or {})
    )
    retrieval_log = RetrievalLog(
        session_id=session.id,
        query=request.message,
        normalized_query=str(retrieval_trace.get("normalized_query") or request.message),
        intent=result.intent,
        filters=dict(retrieval_trace.get("filters") or {}),
        extra_metadata={
            "mode": retrieval_trace.get("mode", "hybrid"),
            "query_terms": list(retrieval_trace.get("query_terms") or []),
            "recall_summary": dict(retrieval_trace.get("recall_summary") or {}),
            "rerank_summary": dict(retrieval_trace.get("rerank_summary") or {}),
            "hit_count": int(retrieval_trace.get("hit_count") or len(result.retrieval_hits)),
            "has_conflict": bool(retrieval_trace.get("has_conflict") or False),
            "final_hits": list(retrieval_trace.get("final_hits") or []),
            "hit_details": list(retrieval_trace.get("hit_details") or []),
            "final_action": result.response.action,
            "confidence_level": classify_confidence(float(result.retrieval_confidence or 0.0)),
            "evidence_status": result.evidence_status,
            "decision_reason": result.decision_reason,
        },
        retrieval_confidence=Decimal(str(round(result.retrieval_confidence, 4))),
        retrieval_reason=str(
            retrieval_trace.get("retrieval_reason") or "knowledge_base_lookup"
        ),
    )
    db.add(retrieval_log)
    db.flush()

    for index, hit in enumerate(result.retrieval_hits, start=1):
        db.add(
            RetrievalLogChunk(
                retrieval_log_id=retrieval_log.id,
                chunk_id=hit.chunk_id,
                rank=index,
                score=Decimal(str(round(hit.score, 6))),
                source_type=hit.source_type,
            )
        )

    response_log = ResponseLog(
        session_id=session.id,
        draft_answer=result.draft_answer,
        final_answer=result.response.answer,
        confidence=Decimal(str(round(result.response.confidence, 4))),
        action=result.response.action,
        risk_level=result.risk_level,
        risk_tags=result.risk_tags,
        suggested_next_action=result.response.action,
        extra_metadata={
            "intent": result.intent,
            "scenario": result.scenario,
            "decision_reason": result.decision_reason,
            "route_source": result.state_snapshot.get("extra_metadata", {}).get("route_source"),
            "route_stage": result.state_snapshot.get("extra_metadata", {}).get("route_stage"),
            "recovery_reason": result.state_snapshot.get("extra_metadata", {}).get("recovery_reason"),
            "router_policy": dict(result.state_snapshot.get("extra_metadata", {}).get("router_policy") or {}),
            "recovery_path": list(result.state_snapshot.get("extra_metadata", {}).get("recovery_path") or []),
            "evidence_status": result.evidence_status,
            "confidence_level": result.confidence_level,
            "tool_status": result.tool_status,
            "model_route": dict(result.model_route or {}),
            "policy_version": AGENT_POLICY_VERSION,
            "prompt_version": _prompt_version_label(result.prompt_versions),
            "prompt_versions": result.prompt_versions,
            "handoff_reason": result.handoff_reason,
            "handoff_payload": (
                result.handoff_payload.model_dump()
                if result.handoff_payload is not None
                else None
            ),
        },
    )
    db.add(response_log)
    db.flush()

    result.response.response_log_id = response_log.id
    result.response_log_id = response_log.id

    for index, citation in enumerate(result.response.citations, start=1):
        db.add(
            ResponseCitation(
                response_log_id=response_log.id,
                chunk_id=citation.chunk_id,
                citation_order=index,
            )
        )

    for index, tool_call in enumerate(result.tool_calls, start=1):
        tool_result = result.tool_results[index - 1] if index - 1 < len(result.tool_results) else {}
        db.add(
            ToolCallLog(
                session_id=session.id,
                response_log_id=response_log.id,
                tool_name=str(tool_call.get("tool_name") or "unknown_tool"),
                arguments=dict(tool_call.get("arguments") or {}),
                result_status=(
                    str(tool_result.get("status"))
                    if tool_result.get("status") is not None
                    else None
                ),
                result_payload=dict(tool_result.get("data") or {}),
                error_code=(
                    str(tool_result.get("error_code"))
                    if tool_result.get("error_code") is not None
                    else None
                ),
                error_message=(
                    str(tool_result.get("error_message"))
                    if tool_result.get("error_message") is not None
                    else None
                ),
                iteration_index=index,
            )
        )

    for trace_node in result.trace_nodes:
        db.add(
            TraceNodeLog(
                session_id=session.id,
                node_name=trace_node.node_name,
                input_summary=trace_node.input_summary,
                output_summary=trace_node.output_summary,
                status=trace_node.status,
                duration_ms=trace_node.duration_ms,
            )
        )

    db.add(
        MessageRecord(
            session_id=session.id,
            role="assistant",
            content=result.response.answer,
            message_order=assistant_order,
            extra_metadata={
                "action": result.response.action,
                "confidence": result.response.confidence,
                "intent": result.intent,
            },
        )
    )

    upsert_conversation_state(
        db,
        tenant_id,
        session.id,
        state=result.state_snapshot,
    )
    refresh_conversation_summary(
        db,
        tenant_id,
        session.id,
        state=result.state_snapshot,
    )

    session.summary = request.message[:120]
    if result.response.action == "handoff":
        session.status = "handoff_pending"
    elif session.status == "handoff_pending":
        session.status = "active"
    session.updated_at = datetime.now(UTC)
    db.commit()
    if result.response.action != "handoff":
        return None

    return create_or_get_handoff_ticket(
        db,
        tenant_id=tenant_id,
        session_id=session.id,
        subject=f"人工接管: {request.message[:40]}",
        summary=result.response.answer,
        handoff_reason=result.handoff_reason,
        handoff_payload=result.handoff_payload,
        latest_customer_message=request.message,
        priority="high" if result.risk_level == "high" else "normal",
        risk_tags=result.risk_tags,
    )


def _persist_runtime_failure(
    db: Session,
    tenant_id: UUID,
    session: SessionRecord,
    request: ChatRequest,
    assistant_order: int,
    *,
    error: Exception,
    persisted_state: dict[str, object] | None = None,
) -> ChatResponsePayload:
    answer = "这条消息处理失败了，我先为你转人工继续跟进，请稍后重试或等待客服接手。"
    handoff_reason = "runtime_internal_error"
    resolved_facts = dict((persisted_state or {}).get("resolved_facts") or {})
    missing_slots = list((persisted_state or {}).get("missing_slots") or [])
    scenario = str((persisted_state or {}).get("scenario") or "unknown_qa")
    intent = str((persisted_state or {}).get("intent") or "unknown")
    handoff_payload = HandoffPayload(
        summary="系统处理当前消息时发生内部异常，已自动转人工继续跟进。",
        scenario=scenario,
        conversation_stage="handoff",
        handoff_reason=handoff_reason,
        customer_message=request.message,
        draft_answer=answer,
        risk_level="high",
        risk_tags=["runtime_failure"],
        resolved_facts=resolved_facts,
        missing_slots=missing_slots,
    )
    response_log = ResponseLog(
        session_id=session.id,
        draft_answer=answer,
        final_answer=answer,
        confidence=Decimal("0.10"),
        action="handoff",
        risk_level="high",
        risk_tags=["runtime_failure"],
        suggested_next_action="handoff",
        extra_metadata={
            "intent": intent,
            "scenario": scenario,
            "decision_reason": "runtime 内部异常，自动转人工兜底。",
            "evidence_status": "not_applicable",
            "confidence_level": "low",
            "tool_status": "not_needed",
            "policy_version": AGENT_POLICY_VERSION,
            "prompt_version": DEFAULT_PROMPT_VERSION,
            "prompt_versions": {},
            "handoff_reason": handoff_reason,
            "handoff_payload": handoff_payload.model_dump(),
            "runtime_error": type(error).__name__,
            "runtime_error_message": str(error),
        },
    )
    db.add(response_log)
    db.flush()

    db.add(
        TraceNodeLog(
            session_id=session.id,
            node_name="runtime_failure",
            input_summary={
                "message": request.message,
                "session_id": str(session.id),
            },
            output_summary={
                "action": "handoff",
                "handoff_reason": handoff_reason,
            },
            status="failed",
            duration_ms=0,
            error_message=f"{type(error).__name__}: {error}",
        )
    )
    db.add(
        MessageRecord(
            session_id=session.id,
            role="assistant",
            content=answer,
            message_order=assistant_order,
            extra_metadata={
                "action": "handoff",
                "confidence": 0.1,
                "intent": intent,
                "runtime_failure": True,
            },
        )
    )

    upsert_conversation_state(
        db,
        tenant_id,
        session.id,
        state={
            "conversation_stage": "handoff",
            "intent": intent,
            "scenario": scenario,
            "resolved_facts": resolved_facts,
            "slots": dict((persisted_state or {}).get("slots") or {}),
            "missing_slots": missing_slots,
            "last_decision": "handoff",
            "last_tool_results": [],
            "extra_metadata": {
                "decision_reason": "runtime 内部异常，自动转人工兜底。",
                "risk_level": "high",
                "confidence_level": "low",
                "policy_version": AGENT_POLICY_VERSION,
                "prompt_version": DEFAULT_PROMPT_VERSION,
                "handoff_reason": handoff_reason,
                "handoff_payload": handoff_payload.model_dump(),
                "runtime_error": type(error).__name__,
            },
        },
    )
    session.status = "handoff_pending"
    session.summary = request.message[:120]
    session.updated_at = datetime.now(UTC)
    db.commit()

    handoff_ticket = create_or_get_handoff_ticket(
        db,
        tenant_id=tenant_id,
        session_id=session.id,
        subject=f"人工接管: {request.message[:40]}",
        summary=answer,
        handoff_reason=handoff_reason,
        handoff_payload=handoff_payload,
        latest_customer_message=request.message,
        priority="high",
        risk_tags=["runtime_failure"],
    )

    return ChatResponsePayload(
        session_id=session.id,
        response_log_id=response_log.id,
        answer=answer,
        confidence=0.1,
        action="handoff",
        citations=[],
        trace_summary=TraceSummary(
            intent=str((persisted_state or {}).get("intent") or "unknown"),
            retrieval_confidence=0.0,
            confidence_level="low",
            hit_count=0,
            has_conflict=False,
            risk_level="high",
        ),
        handoff_reason=handoff_reason,
        handoff_payload=handoff_payload,
        handoff_ticket=handoff_ticket,
        created_at=datetime.now(UTC),
    )


def _prompt_version_label(prompt_versions: dict[str, str]) -> str:
    if not prompt_versions:
        return DEFAULT_PROMPT_VERSION
    versions = sorted(set(prompt_versions.values()))
    if len(versions) == 1:
        return versions[0]
    return "mixed"
