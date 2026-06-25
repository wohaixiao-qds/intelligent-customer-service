from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import FeedbackRecord, ResponseLog, SessionRecord
from app.schemas.feedback import FeedbackCreateRequest, FeedbackItem


def create_feedback(
    db: Session,
    tenant_id: UUID,
    payload: FeedbackCreateRequest,
) -> FeedbackItem | None:
    session = db.scalars(
        select(SessionRecord).where(
            SessionRecord.id == payload.session_id,
            SessionRecord.tenant_id == tenant_id,
        )
    ).first()
    if session is None:
        return None

    response_log = db.scalars(
        select(ResponseLog).where(ResponseLog.id == payload.response_log_id)
    ).first()
    if response_log is None:
        return None
    if response_log.session_id != payload.session_id:
        return None

    feedback = FeedbackRecord(
        session_id=payload.session_id,
        response_log_id=payload.response_log_id,
        feedback_type=payload.feedback_type,
        comment=payload.comment,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return FeedbackItem.model_validate(feedback)
