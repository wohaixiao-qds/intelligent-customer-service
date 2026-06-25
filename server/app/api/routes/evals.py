from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.services.auth_service import AuthenticatedActor
from app.services.eval_service import get_eval_metrics

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/metrics")
def get_metrics(
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
    window_days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> dict[str, object]:
    metrics = get_eval_metrics(db, actor.tenant_id, window_days=window_days)
    return {"code": "OK", "message": "success", "data": metrics.model_dump()}
