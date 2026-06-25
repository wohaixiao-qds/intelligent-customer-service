from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_actor
from app.db.session import get_db
from app.models.auth import Tenant
from app.schemas.auth import BootstrapRequest, LoginRequest
from app.services.audit_service import record_audit_log
from app.services.auth_service import AuthenticatedActor, authenticate_user, bootstrap_enterprise

router = APIRouter(prefix="/auth")
DbSession = Annotated[Session, Depends(get_db)]


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED)
def bootstrap_auth(payload: BootstrapRequest, request: Request, db: DbSession) -> dict[str, object]:
    try:
        response = bootstrap_enterprise(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    tenant = db.scalars(select(Tenant).where(Tenant.id == response.tenant.id)).first()
    if tenant is not None:
        record_audit_log(
            db,
            action="auth.bootstrap",
            resource_type="tenant",
            resource_id=str(tenant.id),
            request=request,
            details={"tenant_slug": tenant.slug, "admin_email": response.user.email},
        )
    return {"code": "OK", "message": "created", "data": response.model_dump()}


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: DbSession) -> dict[str, object]:
    try:
        response = authenticate_user(db, payload)
    except ValueError as exc:
        record_audit_log(
            db,
            action="auth.login",
            resource_type="session",
            resource_id=None,
            result="failed",
            request=request,
            details={"tenant_slug": payload.tenant_slug, "email": payload.email.lower()},
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    actor = AuthenticatedActor(
        tenant_id=response.tenant.id,
        tenant_name=response.tenant.name,
        tenant_slug=response.tenant.slug,
        tenant_status=response.tenant.status,
        user_id=response.user.id,
        email=response.user.email,
        full_name=response.user.full_name,
        user_status=response.user.status,
        role=response.user.role,
    )
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=str(response.user.id),
        actor=actor,
        request=request,
        details={"tenant_slug": response.tenant.slug, "role": response.user.role},
    )
    return {"code": "OK", "message": "success", "data": response.model_dump()}


@router.get("/me")
def get_me(
    actor: Annotated[AuthenticatedActor, Depends(get_current_actor)],
) -> dict[str, object]:
    return {"code": "OK", "message": "success", "data": actor.to_response().model_dump()}
