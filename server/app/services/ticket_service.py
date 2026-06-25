from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.auth import AppUser, TenantMembership
from app.models.chat import SessionRecord
from app.models.ticket import SupportTicket, TicketActivity
from app.schemas.ticket import (
    HandoffPayload,
    TicketActivityItem,
    TicketAssignRequest,
    TicketCreateRequest,
    TicketDetail,
    TicketHandoffSummary,
    TicketListPayload,
    TicketStatusUpdateRequest,
    TicketSummary,
)


def list_tickets(db: Session, tenant_id: UUID) -> TicketListPayload:
    rows = db.scalars(
        select(SupportTicket)
        .where(SupportTicket.tenant_id == tenant_id)
        .order_by(SupportTicket.updated_at.desc())
        .limit(100)
    ).all()
    return TicketListPayload(items=[_to_ticket_summary(row) for row in rows])


def get_ticket_detail(db: Session, tenant_id: UUID, ticket_id: UUID) -> TicketDetail | None:
    ticket = db.scalars(
        select(SupportTicket)
        .where(
            SupportTicket.id == ticket_id,
            SupportTicket.tenant_id == tenant_id,
        )
        .options(selectinload(SupportTicket.activities))
    ).first()
    if ticket is None:
        return None
    return _to_ticket_detail(ticket)


def create_ticket(
    db: Session,
    tenant_id: UUID,
    payload: TicketCreateRequest,
    *,
    actor_user_id: UUID | None,
    source: str = "manual",
) -> TicketDetail | None:
    session = db.scalars(
        select(SessionRecord).where(
            SessionRecord.id == payload.session_id,
            SessionRecord.tenant_id == tenant_id,
        )
    ).first()
    if session is None:
        return None

    ticket = SupportTicket(
        tenant_id=tenant_id,
        session_id=payload.session_id,
        subject=payload.subject,
        summary=payload.summary,
        status="open",
        priority=payload.priority,
        queue_name=payload.queue_name,
        source=source,
        handoff_reason=payload.handoff_reason,
        latest_customer_message=session.summary,
    )
    db.add(ticket)
    db.flush()
    _add_activity(
        db,
        ticket=ticket,
        actor_user_id=actor_user_id,
        activity_type="created",
        note=payload.summary,
        details={"source": source, "priority": payload.priority},
    )
    db.commit()
    db.refresh(ticket)
    return get_ticket_detail(db, tenant_id, ticket.id)


def create_or_get_handoff_ticket(
    db: Session,
    *,
    tenant_id: UUID,
    session_id: UUID,
    subject: str,
    summary: str,
    handoff_reason: str | None,
    handoff_payload: HandoffPayload | None,
    latest_customer_message: str,
    priority: str,
    risk_tags: list[str],
) -> TicketHandoffSummary:
    existing = db.scalars(
        select(SupportTicket)
        .where(
            SupportTicket.tenant_id == tenant_id,
            SupportTicket.session_id == session_id,
            SupportTicket.status.in_(["open", "assigned", "pending_customer"]),
        )
        .order_by(SupportTicket.updated_at.desc())
    ).first()
    if existing is not None:
        existing.summary = summary
        existing.handoff_reason = handoff_reason
        existing.latest_customer_message = latest_customer_message
        existing.priority = priority
        existing.extra_metadata = {
            **existing.extra_metadata,
            "risk_tags": risk_tags,
            "handoff_payload": (
                handoff_payload.model_dump() if handoff_payload is not None else None
            ),
        }
        _add_activity(
            db,
            ticket=existing,
            actor_user_id=None,
            activity_type="handoff_retriggered",
            note=handoff_reason,
            details={
                "risk_tags": risk_tags,
                "handoff_summary": handoff_payload.summary if handoff_payload is not None else None,
            },
        )
        db.commit()
        return TicketHandoffSummary(
            ticket_id=existing.id,
            status=existing.status,
            priority=existing.priority,
            handoff_reason=existing.handoff_reason,
            handoff_payload=handoff_payload,
        )

    ticket = SupportTicket(
        tenant_id=tenant_id,
        session_id=session_id,
        subject=subject,
        summary=summary,
        status="open",
        priority=priority,
        queue_name="after_sales",
        source="chat",
        handoff_reason=handoff_reason,
        latest_customer_message=latest_customer_message,
        extra_metadata={
            "risk_tags": risk_tags,
            "handoff_payload": (
                handoff_payload.model_dump() if handoff_payload is not None else None
            ),
        },
    )
    db.add(ticket)
    db.flush()
    _add_activity(
        db,
        ticket=ticket,
        actor_user_id=None,
        activity_type="auto_handoff_created",
        note=handoff_reason,
        details={
            "risk_tags": risk_tags,
            "priority": priority,
            "handoff_summary": handoff_payload.summary if handoff_payload is not None else None,
        },
    )
    db.commit()
    return TicketHandoffSummary(
        ticket_id=ticket.id,
        status=ticket.status,
        priority=ticket.priority,
        handoff_reason=ticket.handoff_reason,
        handoff_payload=handoff_payload,
    )


def assign_ticket(
    db: Session,
    tenant_id: UUID,
    ticket_id: UUID,
    payload: TicketAssignRequest,
    *,
    actor_user_id: UUID,
) -> TicketDetail | None:
    ticket = db.scalars(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.tenant_id == tenant_id,
        )
    ).first()
    if ticket is None:
        return None

    assignee = db.scalars(
        select(AppUser)
        .join(TenantMembership, TenantMembership.user_id == AppUser.id)
        .where(
            AppUser.id == payload.assigned_user_id,
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.status == "active",
        )
    ).first()
    if assignee is None:
        return None

    ticket.assigned_user_id = payload.assigned_user_id
    ticket.status = "assigned"
    _add_activity(
        db,
        ticket=ticket,
        actor_user_id=actor_user_id,
        activity_type="assigned",
        note=payload.note,
        details={"assigned_user_id": str(payload.assigned_user_id)},
    )
    db.commit()
    return get_ticket_detail(db, tenant_id, ticket_id)


def update_ticket_status(
    db: Session,
    tenant_id: UUID,
    ticket_id: UUID,
    payload: TicketStatusUpdateRequest,
    *,
    actor_user_id: UUID,
) -> TicketDetail | None:
    ticket = db.scalars(
        select(SupportTicket).where(
            SupportTicket.id == ticket_id,
            SupportTicket.tenant_id == tenant_id,
        )
    ).first()
    if ticket is None:
        return None

    ticket.status = payload.status
    _add_activity(
        db,
        ticket=ticket,
        actor_user_id=actor_user_id,
        activity_type="status_updated",
        note=payload.note,
        details={"status": payload.status},
    )
    db.commit()
    return get_ticket_detail(db, tenant_id, ticket_id)


def _add_activity(
    db: Session,
    *,
    ticket: SupportTicket,
    actor_user_id: UUID | None,
    activity_type: str,
    note: str | None,
    details: dict[str, object],
) -> None:
    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            actor_user_id=actor_user_id,
            activity_type=activity_type,
            note=note,
            details=details,
        )
    )


def _to_ticket_summary(ticket: SupportTicket) -> TicketSummary:
    return TicketSummary(
        id=ticket.id,
        session_id=ticket.session_id,
        subject=ticket.subject,
        status=ticket.status,
        priority=ticket.priority,
        queue_name=ticket.queue_name,
        assigned_user_id=ticket.assigned_user_id,
        handoff_reason=ticket.handoff_reason,
        latest_customer_message=ticket.latest_customer_message,
        updated_at=ticket.updated_at,
    )


def _to_ticket_detail(ticket: SupportTicket) -> TicketDetail:
    return TicketDetail(
        **_to_ticket_summary(ticket).model_dump(),
        summary=ticket.summary,
        source=ticket.source,
        extra_metadata=ticket.extra_metadata,
        created_at=ticket.created_at,
        activities=[
            TicketActivityItem(
                id=activity.id,
                actor_user_id=activity.actor_user_id,
                activity_type=activity.activity_type,
                note=activity.note,
                details=activity.details,
                created_at=activity.created_at,
            )
            for activity in ticket.activities
        ],
    )
