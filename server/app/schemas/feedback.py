from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

FeedbackType = Literal["helpful", "unhelpful", "needs_fix"]


class FeedbackCreateRequest(BaseModel):
    session_id: UUID
    response_log_id: UUID
    feedback_type: FeedbackType
    comment: str | None = Field(default=None, max_length=2000)


class FeedbackCreateResponse(BaseModel):
    id: UUID


class FeedbackItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    response_log_id: UUID
    feedback_type: FeedbackType
    comment: str | None
    created_at: datetime
