from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.schemas.knowledge import (
    KnowledgeCreate,
    KnowledgePublishRequest,
    KnowledgeUpdate,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import AuthenticatedActor
from app.services.knowledge_service import (
    create_document,
    delete_document,
    disable_document,
    get_document_detail,
    paginate_documents,
    publish_document,
    update_document,
)

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]


@router.get("")
def get_knowledge_list(
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    category: Annotated[str | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
) -> dict[str, object]:
    data = paginate_documents(
        db,
        actor.tenant_id,
        page=page,
        page_size=page_size,
        category=category,
        status=status,
        q=q,
    )
    return {"code": "OK", "message": "success", "data": data}


@router.get("/{document_id}")
def get_knowledge_detail(
    document_id: UUID,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("agent", "supervisor", "admin"))],
) -> dict[str, object]:
    document = get_document_detail(db, actor.tenant_id, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge not found")
    return {"code": "OK", "message": "success", "data": document}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_knowledge(
    payload: KnowledgeCreate,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    document = create_document(db, actor.tenant_id, payload)
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="knowledge.create",
        resource_type="knowledge_document",
        resource_id=str(document["id"]),
        details={"title": payload.title, "category": payload.category},
    )
    return {"code": "OK", "message": "created", "data": document}


@router.put("/{document_id}")
def update_knowledge(
    document_id: UUID,
    payload: KnowledgeUpdate,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    document = update_document(db, actor.tenant_id, document_id, payload)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="knowledge.update",
        resource_type="knowledge_document",
        resource_id=str(document_id),
        details={"has_content_update": payload.content is not None},
    )
    return {"code": "OK", "message": "success", "data": document}


@router.post("/{document_id}/publish")
def publish_knowledge(
    document_id: UUID,
    payload: KnowledgePublishRequest,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    document = publish_document(db, actor.tenant_id, document_id, payload)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="knowledge.publish",
        resource_type="knowledge_document",
        resource_id=str(document_id),
    )
    return {"code": "OK", "message": "success", "data": document}


@router.post("/{document_id}/disable")
def disable_knowledge(
    document_id: UUID,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    document = disable_document(db, actor.tenant_id, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="knowledge.disable",
        resource_type="knowledge_document",
        resource_id=str(document_id),
    )
    return {"code": "OK", "message": "success", "data": document}


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def delete_knowledge(
    document_id: UUID,
    request: Request,
    db: DbSession,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("supervisor", "admin"))],
) -> dict[str, object]:
    document = delete_document(db, actor.tenant_id, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge not found")
    record_audit_log(
        db,
        actor=actor,
        request=request,
        action="knowledge.delete",
        resource_type="knowledge_document",
        resource_id=str(document_id),
    )
    return {"code": "OK", "message": "success", "data": document}
