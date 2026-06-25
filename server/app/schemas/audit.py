from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AuditLogItem(BaseModel):
    id: UUID
    action: str
    resource_type: str
    resource_id: str | None
    result: str
    details: dict[str, object]
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    actor_user_id: UUID | None


class AuditLogListPayload(BaseModel):
    items: list[AuditLogItem]
