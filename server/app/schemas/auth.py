from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class BootstrapRequest(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=120)
    tenant_slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    admin_email: str = Field(min_length=3, max_length=255)
    admin_name: str = Field(min_length=2, max_length=120)
    admin_password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    tenant_slug: str = Field(min_length=2, max_length=64)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class AuthTenantSummary(BaseModel):
    id: UUID
    name: str
    slug: str
    status: str


class AuthUserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str
    status: str
    role: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    tenant: AuthTenantSummary
    user: AuthUserSummary


class AuthContextResponse(BaseModel):
    tenant: AuthTenantSummary
    user: AuthUserSummary
