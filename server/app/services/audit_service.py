from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.auth import AuditLog
from app.services.auth_service import AuthenticatedActor


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | None,
    result: str = "success",
    actor: AuthenticatedActor | None = None,
    request: Request | None = None,
    details: dict[str, object] | None = None,
) -> None:
    entry = AuditLog(
        tenant_id=actor.tenant_id if actor else None,
        actor_user_id=actor.user_id if actor else None,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        result=result,
        details=details or {},
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent") if request else None,
    )
    db.add(entry)
    db.commit()
