from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.services.auth_service import AuthenticatedActor
from app.services.chat_service import get_trace_detail

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/{session_id}")
def get_trace(
    session_id: UUID,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    trace = get_trace_detail(db, actor.tenant_id, session_id)
    if trace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trace not found")
    return {"code": "OK", "message": "success", "data": trace.model_dump()}
