from __future__ import annotations

from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.chat import FeedbackRecord, ResponseLog, SessionRecord
from app.schemas.feedback import FeedbackCreateRequest
from app.services.feedback_service import create_feedback


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            SessionRecord.__table__,
            ResponseLog.__table__,
            FeedbackRecord.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def test_create_feedback_persists_record_for_matching_session_and_response() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.flush()

    session = SessionRecord(tenant_id=tenant.id, channel="web", status="active")
    db.add(session)
    db.flush()

    response_log = ResponseLog(
        session_id=session.id,
        draft_answer="草稿",
        final_answer="最终回答",
        confidence=Decimal("0.88"),
        action="reply",
        risk_level="low",
        risk_tags=[],
        suggested_next_action="reply",
        extra_metadata={},
    )
    db.add(response_log)
    db.commit()

    feedback = create_feedback(
        db,
        tenant.id,
        FeedbackCreateRequest(
            session_id=session.id,
            response_log_id=response_log.id,
            feedback_type="unhelpful",
            comment="没有解释清楚退款条件",
        ),
    )

    assert feedback is not None
    assert feedback.feedback_type == "unhelpful"
    assert feedback.comment == "没有解释清楚退款条件"
    assert db.query(FeedbackRecord).count() == 1


def test_create_feedback_rejects_mismatched_session_and_response() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.flush()

    session_a = SessionRecord(tenant_id=tenant.id, channel="web", status="active")
    session_b = SessionRecord(tenant_id=tenant.id, channel="web", status="active")
    db.add_all([session_a, session_b])
    db.flush()

    response_log = ResponseLog(
        session_id=session_a.id,
        draft_answer="草稿",
        final_answer="最终回答",
        confidence=Decimal("0.70"),
        action="reply",
        risk_level="low",
        risk_tags=[],
        suggested_next_action="reply",
        extra_metadata={},
    )
    db.add(response_log)
    db.commit()

    feedback = create_feedback(
        db,
        tenant.id,
        FeedbackCreateRequest(
            session_id=session_b.id,
            response_log_id=response_log.id,
            feedback_type="needs_fix",
        ),
    )

    assert feedback is None
    assert db.query(FeedbackRecord).count() == 0
