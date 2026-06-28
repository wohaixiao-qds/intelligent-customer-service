from __future__ import annotations

from datetime import datetime
from typing import Any
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

KnowledgeCategory = Literal["product", "policy", "campaign", "sop"]


class KnowledgeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    category: KnowledgeCategory
    tags: list[str] = Field(default_factory=list)
    source: str = Field(min_length=1, max_length=255)
    source_ref: str | None = Field(default=None, max_length=255)
    priority: int = 50
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    owner: str | None = Field(default=None, max_length=64)
    extra_metadata: dict[str, Any] = Field(default_factory=dict)
    content: str = Field(min_length=1)


class KnowledgeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    category: KnowledgeCategory | None = None
    tags: list[str] | None = None
    source: str | None = Field(default=None, min_length=1, max_length=255)
    source_ref: str | None = Field(default=None, max_length=255)
    priority: int | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    owner: str | None = Field(default=None, max_length=64)
    extra_metadata: dict[str, Any] | None = None
    content: str | None = None
    change_summary: str | None = None


class KnowledgePublishRequest(BaseModel):
    version_id: UUID | None = None


class KnowledgeVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version: str
    content: str
    change_summary: str | None
    is_active: bool
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    status: str
    priority: int
    extra_metadata: dict[str, Any]
    updated_at: datetime


class KnowledgeDocumentDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    tags: list[str]
    source: str
    source_ref: str | None
    status: str
    priority: int
    effective_from: datetime | None
    effective_to: datetime | None
    owner: str | None
    extra_metadata: dict[str, Any]
    current_version_id: UUID | None
    versions: list[KnowledgeVersionRead]
    updated_at: datetime
