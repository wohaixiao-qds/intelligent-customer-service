from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import AppUser, Tenant, TenantMembership
from app.schemas.auth import (
    AuthContextResponse,
    AuthTenantSummary,
    AuthTokenResponse,
    AuthUserSummary,
    BootstrapRequest,
    LoginRequest,
)
from app.services.security import create_access_token, hash_password, verify_password


@dataclass(slots=True)
class AuthenticatedActor:
    tenant_id: UUID
    tenant_name: str
    tenant_slug: str
    tenant_status: str
    user_id: UUID
    email: str
    full_name: str
    user_status: str
    role: str

    def to_response(self) -> AuthContextResponse:
        return AuthContextResponse(
            tenant=AuthTenantSummary(
                id=self.tenant_id,
                name=self.tenant_name,
                slug=self.tenant_slug,
                status=self.tenant_status,
            ),
            user=AuthUserSummary(
                id=self.user_id,
                email=self.email,
                full_name=self.full_name,
                status=self.user_status,
                role=self.role,
            ),
        )


def bootstrap_enterprise(db: Session, payload: BootstrapRequest) -> AuthTokenResponse:
    tenant_count = db.scalar(select(func.count()).select_from(Tenant)) or 0
    if tenant_count > 0:
        raise ValueError("Bootstrap is only available before the first tenant is created")

    password_salt, password_hash = hash_password(payload.admin_password)

    tenant = Tenant(name=payload.tenant_name, slug=payload.tenant_slug, status="active")
    user = AppUser(
        email=payload.admin_email.lower(),
        full_name=payload.admin_name,
        password_salt=password_salt,
        password_hash=password_hash,
        status="active",
    )
    membership = TenantMembership(tenant=tenant, user=user, role="admin", status="active")
    db.add_all([tenant, user, membership])
    db.commit()
    db.refresh(tenant)
    db.refresh(user)
    return issue_token_for_membership(tenant, user, membership.role)


def authenticate_user(db: Session, payload: LoginRequest) -> AuthTokenResponse:
    statement = (
        select(Tenant, AppUser, TenantMembership)
        .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
        .join(AppUser, AppUser.id == TenantMembership.user_id)
        .where(
            Tenant.slug == payload.tenant_slug,
            func.lower(AppUser.email) == payload.email.lower(),
            TenantMembership.status == "active",
        )
    )
    row = db.execute(statement).first()
    if row is None:
        raise ValueError("Invalid tenant or user credentials")

    tenant, user, membership = row
    if tenant.status != "active" or user.status != "active":
        raise ValueError("Account is inactive")

    if not verify_password(payload.password, user.password_salt, user.password_hash):
        raise ValueError("Invalid tenant or user credentials")

    user.last_login_at = datetime.now(UTC)
    db.commit()

    return issue_token_for_membership(tenant, user, membership.role)


def get_actor_by_membership(
    db: Session,
    tenant_id: UUID,
    user_id: UUID,
) -> AuthenticatedActor | None:
    statement = (
        select(Tenant, AppUser, TenantMembership)
        .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
        .join(AppUser, AppUser.id == TenantMembership.user_id)
        .where(
            Tenant.id == tenant_id,
            AppUser.id == user_id,
            TenantMembership.status == "active",
        )
    )
    row = db.execute(statement).first()
    if row is None:
        return None

    tenant, user, membership = row
    if tenant.status != "active" or user.status != "active":
        return None

    return AuthenticatedActor(
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        tenant_slug=tenant.slug,
        tenant_status=tenant.status,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        user_status=user.status,
        role=membership.role,
    )


def ensure_default_enterprise(db: Session) -> tuple[Tenant, AppUser, TenantMembership]:
    existing_tenant = db.scalars(select(Tenant).order_by(Tenant.created_at.asc())).first()
    if existing_tenant is not None:
        membership = db.scalars(
            select(TenantMembership).where(TenantMembership.tenant_id == existing_tenant.id)
        ).first()
        if membership is not None:
            user = db.get(AppUser, membership.user_id)
            if user is not None:
                return existing_tenant, user, membership

        user = db.scalars(
            select(AppUser).where(func.lower(AppUser.email) == "admin@demo.local")
        ).first()
        if user is None:
            salt, digest = hash_password("Admin@123456")
            user = AppUser(
                email="admin@demo.local",
                full_name="Demo Admin",
                password_salt=salt,
                password_hash=digest,
                status="active",
            )
            db.add(user)
            db.flush()

        membership = TenantMembership(
            tenant=existing_tenant,
            user=user,
            role="admin",
            status="active",
        )
        db.add(membership)
        db.commit()
        db.refresh(user)
        db.refresh(membership)
        return existing_tenant, user, membership

    salt, digest = hash_password("Admin@123456")
    tenant = Tenant(name="Demo Enterprise", slug="demo-enterprise", status="active")
    user = AppUser(
        email="admin@demo.local",
        full_name="Demo Admin",
        password_salt=salt,
        password_hash=digest,
        status="active",
    )
    membership = TenantMembership(tenant=tenant, user=user, role="admin", status="active")
    db.add_all([tenant, user, membership])
    db.commit()
    db.refresh(tenant)
    db.refresh(user)
    db.refresh(membership)
    return tenant, user, membership


def issue_token_for_membership(tenant: Tenant, user: AppUser, role: str) -> AuthTokenResponse:
    access_token, expires_at = create_access_token(
        {
            "tenant_id": str(tenant.id),
            "user_id": str(user.id),
            "role": role,
            "email": user.email,
        }
    )
    return AuthTokenResponse(
        access_token=access_token,
        expires_at=expires_at,
        tenant=AuthTenantSummary(
            id=tenant.id,
            name=tenant.name,
            slug=tenant.slug,
            status=tenant.status,
        ),
        user=AuthUserSummary(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            status=user.status,
            role=role,
        ),
    )
