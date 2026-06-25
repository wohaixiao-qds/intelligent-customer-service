from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.schemas.ticket import (
    TicketAssignRequest,
    TicketCreateRequest,
    TicketStatusUpdateRequest,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import AuthenticatedActor
from app.services.ticket_service import (
    assign_ticket,
    create_ticket,
    get_ticket_detail,
    list_tickets,
    update_ticket_status,
)

router = APIRouter(prefix="/tickets")
DbSession = Annotated[Session, Depends(get_db)]


@router.get("")
def get_tickets(
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    payload = list_tickets(db, actor.tenant_id)
    return {"code": "OK", "message": "success", "data": payload.model_dump()}


@router.get("/{ticket_id}")
def get_ticket(
    ticket_id: UUID,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    ticket = get_ticket_detail(db, actor.tenant_id, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return {"code": "OK", "message": "success", "data": ticket.model_dump()}


@router.post("", status_code=status.HTTP_201_CREATED)
def post_ticket(
    payload: TicketCreateRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    ticket = create_ticket(
        db,
        actor.tenant_id,
        payload,
        actor_user_id=actor.user_id,
    )
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="ticket.create",
        resource_type="support_ticket",
        resource_id=str(ticket.id),
        details={"session_id": str(ticket.session_id), "priority": ticket.priority},
    )
    return {"code": "OK", "message": "created", "data": ticket.model_dump()}


@router.post("/{ticket_id}/assign")
def post_ticket_assignment(
    ticket_id: UUID,
    payload: TicketAssignRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    ticket = assign_ticket(
        db,
        actor.tenant_id,
        ticket_id,
        payload,
        actor_user_id=actor.user_id,
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket or assignee not found",
        )
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="ticket.assign",
        resource_type="support_ticket",
        resource_id=str(ticket_id),
        details={"assigned_user_id": str(payload.assigned_user_id)},
    )
    return {"code": "OK", "message": "success", "data": ticket.model_dump()}


@router.post("/{ticket_id}/status")
def post_ticket_status(
    ticket_id: UUID,
    payload: TicketStatusUpdateRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    ticket = update_ticket_status(
        db,
        actor.tenant_id,
        ticket_id,
        payload,
        actor_user_id=actor.user_id,
    )
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="ticket.status_update",
        resource_type="support_ticket",
        resource_id=str(ticket_id),
        details={"status": payload.status},
    )
    return {"code": "OK", "message": "success", "data": ticket.model_dump()}
