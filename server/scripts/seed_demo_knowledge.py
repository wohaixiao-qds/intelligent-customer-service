from __future__ import annotations

import json
from pathlib import Path

from app.db.session import SessionLocal
from app.schemas.knowledge import KnowledgeCreate, KnowledgePublishRequest, KnowledgeUpdate
from app.services.auth_service import ensure_default_enterprise
from app.services.knowledge_service import (
    create_document,
    get_document_detail,
    list_documents,
    publish_document,
    update_document,
)

DATA_FILE = Path(__file__).resolve().parent / "data" / "demo_knowledge.json"


def _load_documents() -> list[KnowledgeCreate]:
    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [KnowledgeCreate.model_validate(item) for item in payload]


def main() -> None:
    demo_documents = _load_documents()

    with SessionLocal() as db:
        tenant, _, _ = ensure_default_enterprise(db)
        existing_documents = {item.title: item.id for item in list_documents(db, tenant.id)}

        created_count = 0
        updated_count = 0
        unchanged_count = 0

        for payload in demo_documents:
            document_id = existing_documents.get(payload.title)
            if document_id is None:
                created = create_document(db, tenant.id, payload)
                publish_document(db, tenant.id, created["id"], KnowledgePublishRequest())
                created_count += 1
                continue

            detail = get_document_detail(db, tenant.id, document_id)
            active_version = next(
                (
                    version
                    for version in detail.versions
                    if version.id == detail.current_version_id or version.is_active
                ),
                None,
            )

            content_changed = active_version is None or active_version.content != payload.content
            metadata_changed = any(
                (
                    detail.category != payload.category,
                    detail.tags != payload.tags,
                    detail.source != payload.source,
                    detail.source_ref != payload.source_ref,
                    detail.priority != payload.priority,
                    detail.effective_from != payload.effective_from,
                    detail.effective_to != payload.effective_to,
                    detail.owner != payload.owner,
                )
            )

            if not content_changed and not metadata_changed and detail.status == "published":
                unchanged_count += 1
                continue

            update_document(
                db,
                tenant.id,
                document_id,
                KnowledgeUpdate(
                    category=payload.category,
                    tags=payload.tags,
                    source=payload.source,
                    source_ref=payload.source_ref,
                    priority=payload.priority,
                    effective_from=payload.effective_from,
                    effective_to=payload.effective_to,
                    owner=payload.owner,
                    content=payload.content if content_changed else None,
                    change_summary="Refresh enterprise demo dataset",
                ),
            )
            publish_document(db, tenant.id, document_id, KnowledgePublishRequest())
            updated_count += 1

    print(
        "Demo knowledge ready. "
        f"total={len(demo_documents)} created={created_count} "
        f"updated={updated_count} unchanged={unchanged_count}"
    )


if __name__ == "__main__":
    main()
