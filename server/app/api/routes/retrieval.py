from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.schemas.retrieval import RetrievalQueryRequest, RetrievalResult
from app.services.auth_service import AuthenticatedActor
from app.services.query_rewrite import rewrite_query
from app.services.retrieval_service import search_knowledge_with_trace

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.post("/query")
def query_retrieval(
    payload: RetrievalQueryRequest,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    rewrite = rewrite_query(payload.query)
    retrieval_payload = payload.model_copy(
        update={
            "query": rewrite.normalized_query,
            "category": payload.category or rewrite.category_hint,
        }
    )
    search_result = search_knowledge_with_trace(db, actor.tenant_id, retrieval_payload)
    result = RetrievalResult(
        mode=retrieval_payload.mode,
        normalized_query=rewrite.normalized_query,
        intent=rewrite.intent,
        category_hint=retrieval_payload.category,
        hits=search_result.hits,
    )
    return {"code": "OK", "message": "success", "data": result.model_dump()}
