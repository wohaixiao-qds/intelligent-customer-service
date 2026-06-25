from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies.auth import get_current_actor
from app.db.session import get_db
from app.main import app
from app.models.auth import Tenant
from app.models.base import Base
from app.models.chat import FeedbackRecord, ResponseLog, SessionRecord, ToolCallLog
from app.services.auth_service import AuthenticatedActor


def _make_test_session() -> tuple[Session, Tenant]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            SessionRecord.__table__,
            ResponseLog.__table__,
            ToolCallLog.__table__,
            FeedbackRecord.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    db = session_factory()
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return db, tenant


def test_eval_metrics_api_returns_dashboard_payload() -> None:
    db, tenant = _make_test_session()
    now = datetime.now(UTC)

    session_a = SessionRecord(
        tenant_id=tenant.id,
        channel="web",
        status="active",
        updated_at=now,
    )
    session_b = SessionRecord(
        tenant_id=tenant.id,
        channel="web",
        status="handoff_pending",
        updated_at=now - timedelta(days=1),
    )
    db.add_all([session_a, session_b])
    db.flush()

    response_a = ResponseLog(
        session_id=session_a.id,
        draft_answer="草稿 A",
        final_answer="最终回答 A",
        confidence=Decimal("0.90"),
        action="reply",
        risk_level="low",
        risk_tags=[],
        suggested_next_action="reply",
        extra_metadata={"scenario": "order_tracking"},
        created_at=now,
    )
    response_b = ResponseLog(
        session_id=session_b.id,
        draft_answer="草稿 B",
        final_answer="最终回答 B",
        confidence=Decimal("0.40"),
        action="handoff",
        risk_level="high",
        risk_tags=["sensitive_after_sales"],
        suggested_next_action="handoff",
        extra_metadata={"scenario": "complaint_escalation"},
        created_at=now - timedelta(days=1),
    )
    db.add_all([response_a, response_b])
    db.flush()

    db.add_all(
        [
            ToolCallLog(
                session_id=session_a.id,
                response_log_id=response_a.id,
                tool_name="query_logistics",
                arguments={"order_id": "A123456"},
                result_status="success",
                result_payload={"latest_node": "已到达上海转运中心"},
                iteration_index=1,
                created_at=now,
            ),
            ToolCallLog(
                session_id=session_b.id,
                response_log_id=response_b.id,
                tool_name="query_refund",
                arguments={"order_id": "B123456"},
                result_status="failed",
                result_payload={},
                error_code="timeout",
                error_message="timed out",
                iteration_index=1,
                created_at=now - timedelta(days=1),
            ),
            FeedbackRecord(
                session_id=session_b.id,
                response_log_id=response_b.id,
                feedback_type="needs_fix",
                comment="应该先解释再转人工",
                created_at=now - timedelta(days=1),
            ),
        ]
    )
    db.commit()

    actor = AuthenticatedActor(
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        tenant_slug=tenant.slug,
        tenant_status=tenant.status,
        user_id=tenant.id,
        email="admin@demo.local",
        full_name="Demo Admin",
        user_status="active",
        role="admin",
    )

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_actor] = lambda: actor
    client = TestClient(app)

    response = client.get("/api/evals/metrics?window_days=7")

    app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()["data"]
    assert payload["summary"]["total_sessions"] == 2
    assert payload["summary"]["total_responses"] == 2
    assert payload["summary"]["handoff_count"] == 1
    assert payload["summary"]["tool_success_rate"] == 0.5
    assert payload["summary"]["negative_feedback_count"] == 1
    assert {item["scenario"] for item in payload["scenario_breakdown"]} == {
        "complaint_escalation",
        "order_tracking",
    }
    assert len(payload["daily"]) == 7
