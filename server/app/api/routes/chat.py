from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.schemas.chat import ChatRequest
from app.services.audit_service import record_audit_log
from app.services.auth_service import AuthenticatedActor
from app.services.chat_service import (
    execute_chat,
    get_session_detail,
    get_session_state_detail,
    list_session_summaries,
    stream_chat,
)

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.post("")
def create_chat(
    payload: ChatRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    request_payload = payload.model_copy(update={"user_id": payload.user_id or str(actor.user_id)})
    response = execute_chat(db, actor.tenant_id, request_payload)
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="chat.create",
        resource_type="session",
        resource_id=str(response.session_id) if response.session_id else None,
        details={
            "action": response.action,
            "channel": request_payload.channel,
            "handoff_ticket_id": (
                str(response.handoff_ticket.ticket_id) if response.handoff_ticket else None
            ),
        },
    )
    if response.handoff_ticket is not None:
        record_audit_log(
            db,
            actor=actor,
            request=request,
            action="ticket.auto_handoff",
            resource_type="support_ticket",
            resource_id=str(response.handoff_ticket.ticket_id),
            details={"session_id": str(response.session_id) if response.session_id else None},
    )
    return {"code": "OK", "message": "success", "data": response.model_dump()}


@router.post("/stream")
def stream_create_chat(
    payload: ChatRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> StreamingResponse:
    """Server-Sent Events stream for one chat turn.

    Emits ``data: {json}\\n\\n`` blocks: node progress, answer_start,
    answer_delta (real LLM tokens), and a final done/error with the persisted
    response payload.
    """
    request_payload = payload.model_copy(update={"user_id": payload.user_id or str(actor.user_id)})
    return StreamingResponse(
        stream_chat(db, actor.tenant_id, request_payload),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable proxy buffering (nginx)
        },
    )


@router.get("")
def list_chat_sessions(
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> dict[str, object]:
    payload = list_session_summaries(
        db,
        actor.tenant_id,
        actor_user_id=actor.user_id,
        limit=limit,
    )
    return {"code": "OK", "message": "success", "data": payload.model_dump()}


@router.get("/{session_id}")
def get_chat_session(
    session_id: UUID,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    session = get_session_detail(db, actor.tenant_id, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return {"code": "OK", "message": "success", "data": session.model_dump()}


@router.get("/{session_id}/state")
def get_chat_session_state(
    session_id: UUID,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    state = get_session_state_detail(db, actor.tenant_id, session_id)
    if state is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session state not found")
    return {"code": "OK", "message": "success", "data": state.model_dump()}
