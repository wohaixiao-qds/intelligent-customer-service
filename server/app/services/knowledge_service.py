from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeVersion
from app.schemas.knowledge import (
    KnowledgeCreate,
    KnowledgeDocumentDetail,
    KnowledgeDocumentListItem,
    KnowledgePublishRequest,
    KnowledgeUpdate,
)
from app.services.chunking import build_chunks
from app.services.embedding import embed_text


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _next_version_label(existing_labels: list[str]) -> str:
    if not existing_labels:
        return "v1.0"

    latest = sorted(
        existing_labels,
        key=lambda label: tuple(int(part) for part in label.removeprefix("v").split(".")),
    )[-1]
    major, minor = (int(part) for part in latest.removeprefix("v").split("."))
    return f"v{major}.{minor + 1}"


def list_documents(db: Session, tenant_id: UUID) -> list[KnowledgeDocumentListItem]:
    query = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.tenant_id == tenant_id)
        .order_by(KnowledgeDocument.updated_at.desc())
    )
    documents = db.scalars(query).all()
    return [KnowledgeDocumentListItem.model_validate(document) for document in documents]


def paginate_documents(
    db: Session,
    tenant_id: UUID,
    *,
    page: int = 1,
    page_size: int = 10,
    category: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> dict[str, object]:
    page = max(1, page)
    page_size = max(1, min(page_size, 100))

    where_clauses = [KnowledgeDocument.tenant_id == tenant_id]
    if category:
        where_clauses.append(KnowledgeDocument.category == category)
    if status:
        where_clauses.append(KnowledgeDocument.status == status)
    if q:
        where_clauses.append(KnowledgeDocument.title.ilike(f"%{q.strip()}%"))

    base = select(KnowledgeDocument).where(*where_clauses)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0

    documents = db.scalars(
        base.order_by(KnowledgeDocument.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [KnowledgeDocumentListItem.model_validate(document) for document in documents]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def delete_document(db: Session, tenant_id: UUID, document_id: UUID) -> dict[str, object] | None:
    document = db.scalars(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant_id,
        )
    ).first()
    if document is None:
        return None

    db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
    db.delete(document)
    db.commit()
    return {"id": document_id, "status": "deleted"}


def get_document_detail(
    db: Session,
    tenant_id: UUID,
    document_id: UUID,
) -> KnowledgeDocumentDetail | None:
    query = (
        select(KnowledgeDocument)
        .where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant_id,
        )
        .options(selectinload(KnowledgeDocument.versions))
    )
    document = db.scalars(query).first()
    if document is None:
        return None
    return KnowledgeDocumentDetail.model_validate(document)


def create_document(db: Session, tenant_id: UUID, payload: KnowledgeCreate) -> dict[str, object]:
    document = KnowledgeDocument(
        tenant_id=tenant_id,
        title=payload.title,
        category=payload.category,
        tags=payload.tags,
        source=payload.source,
        source_ref=payload.source_ref,
        priority=payload.priority,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        owner=payload.owner,
        extra_metadata=payload.extra_metadata,
        status="draft",
    )
    version = KnowledgeVersion(
        document=document,
        version="v1.0",
        content=payload.content,
        change_summary="Initial version",
        is_active=False,
    )
    db.add_all([document, version])
    db.commit()
    db.refresh(document)
    db.refresh(version)
    return {
        "id": document.id,
        "status": document.status,
        "version": version.version,
    }


def update_document(
    db: Session,
    tenant_id: UUID,
    document_id: UUID,
    payload: KnowledgeUpdate,
) -> dict[str, object] | None:
    document = db.scalars(
        select(KnowledgeDocument)
        .where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant_id,
        )
        .options(selectinload(KnowledgeDocument.versions))
    ).first()
    if document is None:
        return None

    if payload.title is not None:
        document.title = payload.title
    if payload.category is not None:
        document.category = payload.category
    if payload.tags is not None:
        document.tags = payload.tags
    if payload.source is not None:
        document.source = payload.source
    if payload.source_ref is not None:
        document.source_ref = payload.source_ref
    if payload.priority is not None:
        document.priority = payload.priority
    if payload.effective_from is not None:
        document.effective_from = payload.effective_from
    if payload.effective_to is not None:
        document.effective_to = payload.effective_to
    if payload.owner is not None:
        document.owner = payload.owner
    if payload.extra_metadata is not None:
        document.extra_metadata = payload.extra_metadata

    if payload.content:
        existing_labels = [version.version for version in document.versions]
        version = KnowledgeVersion(
            document=document,
            version=_next_version_label(existing_labels),
            content=payload.content,
            change_summary=payload.change_summary,
            is_active=False,
        )
        db.add(version)

    document.updated_at = _utcnow()
    db.commit()
    db.refresh(document)
    return {"id": document.id, "status": document.status}


def publish_document(
    db: Session,
    tenant_id: UUID,
    document_id: UUID,
    payload: KnowledgePublishRequest,
) -> dict[str, object] | None:
    query = (
        select(KnowledgeDocument)
        .where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant_id,
        )
        .options(selectinload(KnowledgeDocument.versions))
    )
    document = db.scalars(query).first()
    if document is None:
        return None

    version = None
    if payload.version_id is not None:
        version = next((item for item in document.versions if item.id == payload.version_id), None)
    elif document.versions:
        version = document.versions[-1]

    if version is None:
        return None

    for item in document.versions:
        item.is_active = item.id == version.id

    version.published_at = _utcnow()
    document.current_version_id = version.id
    document.status = "published"
    document.updated_at = _utcnow()

    db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
    for candidate in build_chunks(version.content):
        db.add(
            KnowledgeChunk(
                document_id=document.id,
                version_id=version.id,
                chunk_index=candidate.chunk_index,
                content=candidate.content,
                summary=candidate.summary,
                keywords=candidate.keywords,
                token_count=candidate.token_count,
                embedding=embed_text(candidate.content),
                created_at=candidate.created_at,
            )
        )

    db.commit()
    return {
        "id": document.id,
        "status": document.status,
        "current_version_id": document.current_version_id,
    }


def disable_document(db: Session, tenant_id: UUID, document_id: UUID) -> dict[str, object] | None:
    document = db.scalars(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.tenant_id == tenant_id,
        )
    ).first()
    if document is None:
        return None

    document.status = "disabled"
    document.updated_at = _utcnow()
    db.commit()
    return {"id": document.id, "status": document.status}
