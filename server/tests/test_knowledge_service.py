from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeVersion
from app.schemas.knowledge import KnowledgeCreate, KnowledgeUpdate
from app.services.knowledge_service import create_document, get_document_detail, update_document


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            KnowledgeDocument.__table__,
            KnowledgeVersion.__table__,
            KnowledgeChunk.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def test_knowledge_service_persists_extra_metadata() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()

    created = create_document(
        db,
        tenant.id,
        KnowledgeCreate(
            title="售后规则",
            category="policy",
            tags=["after-sales"],
            source="test",
            priority=80,
            owner="service-ops",
            extra_metadata={
                "domain": "after_sales",
                "subdomain": "warranty_rule",
                "journey_stage": "after_sales",
                "knowledge_type": "policy",
            },
            content="保修与维修规则说明。",
        ),
    )

    detail = get_document_detail(db, tenant.id, created["id"])

    assert detail is not None
    assert detail.extra_metadata["domain"] == "after_sales"
    assert detail.extra_metadata["knowledge_type"] == "policy"

    update_document(
        db,
        tenant.id,
        created["id"],
        KnowledgeUpdate(
            extra_metadata={
                "domain": "after_sales",
                "subdomain": "reverse_logistics",
                "journey_stage": "after_sales",
                "knowledge_type": "sop",
            }
        ),
    )

    updated = get_document_detail(db, tenant.id, created["id"])

    assert updated is not None
    assert updated.extra_metadata["subdomain"] == "reverse_logistics"
    assert updated.extra_metadata["knowledge_type"] == "sop"
