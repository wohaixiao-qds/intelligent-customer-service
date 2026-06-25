from __future__ import annotations

from pydantic import BaseModel, Field


class PromptStatePayload(BaseModel):
    name: str
    published_version: str
    available_versions: list[str]
    rollout_version: str | None = None
    rollout_percentage: int = Field(ge=0, le=100)


class PromptPublishRequest(BaseModel):
    name: str
    published_version: str
    rollout_version: str | None = None
    rollout_percentage: int = Field(default=0, ge=0, le=100)
