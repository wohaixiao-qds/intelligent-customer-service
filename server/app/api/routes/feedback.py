from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.schemas.feedback import FeedbackCreateRequest, FeedbackCreateResponse
from app.services.audit_service import record_audit_log
from app.services.auth_service import AuthenticatedActor
from app.services.feedback_service import create_feedback

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.post("", status_code=status.HTTP_201_CREATED)
def post_feedback(
    payload: FeedbackCreateRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    feedback = create_feedback(db, actor.tenant_id, payload)
    if feedback is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session or response log not found",
        )
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="feedback.create",
        resource_type="feedback",
        resource_id=str(feedback.id),
        details={
            "session_id": str(payload.session_id),
            "response_log_id": str(payload.response_log_id),
            "feedback_type": payload.feedback_type,
        },
    )
    return {
        "code": "OK",
        "message": "created",
        "data": FeedbackCreateResponse(id=feedback.id).model_dump(),
    }
