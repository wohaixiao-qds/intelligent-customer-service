from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.models.auth import AuditLog
from app.schemas.audit import AuditLogItem, AuditLogListPayload
from app.services.auth_service import AuthenticatedActor

router = APIRouter(prefix="/audit-logs")
DbSession = Annotated[Session, Depends(get_db)]


@router.get("")
def list_audit_logs(
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.tenant_id == actor.tenant_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    ).all()
    payload = AuditLogListPayload(
        items=[
            AuditLogItem(
                id=row.id,
                action=row.action,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                result=row.result,
                details=row.details,
                ip_address=row.ip_address,
                user_agent=row.user_agent,
                created_at=row.created_at,
                actor_user_id=row.actor_user_id,
            )
            for row in rows
        ]
    )
    return {"code": "OK", "message": "success", "data": payload.model_dump()}
