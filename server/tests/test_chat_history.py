from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.chat import MessageRecord, SessionRecord
from app.services.chat_service import list_session_summaries


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            SessionRecord.__table__,
            MessageRecord.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def test_list_session_summaries_returns_actor_sessions_and_legacy_unassigned_sessions() -> None:
    db = _make_test_session()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.flush()

    actor_user_id = uuid4()
    other_user_id = uuid4()
    now = datetime.now(UTC)

    actor_session = SessionRecord(
        tenant_id=tenant.id,
        user_id=str(actor_user_id),
        channel="web",
        status="active",
        summary="演员自己的会话",
        updated_at=now,
    )
    legacy_session = SessionRecord(
        tenant_id=tenant.id,
        user_id=None,
        channel="web",
        status="handoff_pending",
        summary="旧版未归属会话",
        updated_at=now - timedelta(minutes=5),
    )
    other_session = SessionRecord(
        tenant_id=tenant.id,
        user_id=str(other_user_id),
        channel="web",
        status="active",
        summary="其他人的会话",
        updated_at=now - timedelta(minutes=10),
    )
    db.add_all([actor_session, legacy_session, other_session])
    db.flush()

    db.add_all(
        [
            MessageRecord(
                session_id=actor_session.id,
                role="user",
                content="优惠券退款怎么算",
                message_order=1,
            ),
            MessageRecord(
                session_id=actor_session.id,
                role="assistant",
                content="按实付金额退款",
                message_order=2,
            ),
            MessageRecord(
                session_id=legacy_session.id,
                role="user",
                content="我要投诉",
                message_order=1,
            ),
        ]
    )
    db.commit()

    payload = list_session_summaries(
        db,
        tenant.id,
        actor_user_id=actor_user_id,
        limit=20,
    )

    assert [item.summary for item in payload.items] == ["演员自己的会话", "旧版未归属会话"]
    assert [item.message_count for item in payload.items] == [2, 1]

