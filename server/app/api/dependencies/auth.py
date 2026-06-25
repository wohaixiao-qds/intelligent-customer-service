from __future__ import annotations

from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.auth_service import AuthenticatedActor, get_actor_by_membership
from app.services.security import parse_access_token

bearer_scheme = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


def get_current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> AuthenticatedActor:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    try:
        payload = parse_access_token(credentials.credentials)
        tenant_id = UUID(str(payload["tenant_id"]))
        user_id = UUID(str(payload["user_id"]))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        ) from exc

    actor = get_actor_by_membership(db, tenant_id=tenant_id, user_id=user_id)
    if actor is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Actor no longer active",
        )

    return actor


def require_roles(*roles: str) -> Callable[[AuthenticatedActor], AuthenticatedActor]:
    allowed = set(roles)

    def dependency(
        actor: Annotated[AuthenticatedActor, Depends(get_current_actor)],
    ) -> AuthenticatedActor:
        if actor.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role for this action",
            )
        return actor

    return dependency
