from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models.auth import Tenant
from app.models.base import Base
from app.models.chat import MessageRecord, ResponseLog, RetrievalLog, SessionRecord
from app.services import history_replay_service


def _make_test_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        engine,
        tables=[
            Tenant.__table__,
            SessionRecord.__table__,
            MessageRecord.__table__,
            ResponseLog.__table__,
            RetrievalLog.__table__,
        ],
    )
    session_factory = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)
    return session_factory()


def _seed_problem_session(db: Session) -> SessionRecord:
    tenant = Tenant(name="Demo", slug="demo")
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    session = SessionRecord(
        tenant_id=tenant.id,
        user_id="user-123",
        channel="web",
        status="active",
        summary="蓝牙耳机进水了 能修吗",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    db.add_all(
        [
            MessageRecord(
                session_id=session.id,
                role="user",
                content="优惠券用了以后退款金额怎么算？",
                message_order=1,
            ),
            MessageRecord(
                session_id=session.id,
                role="assistant",
                content="旧的优惠券回复",
                message_order=2,
            ),
            MessageRecord(
                session_id=session.id,
                role="user",
                content="蓝牙耳机进水了 能修吗",
                message_order=3,
            ),
            MessageRecord(
                session_id=session.id,
                role="assistant",
                content="为了继续处理你的问题，请补充更具体的信息。",
                message_order=4,
            ),
        ]
    )
    db.add_all(
        [
            ResponseLog(
                session_id=session.id,
                draft_answer="旧的优惠券回复",
                final_answer="旧的优惠券回复",
                confidence=Decimal("0.95"),
                action="reply",
                extra_metadata={"scenario": "campaign_qa", "decision_reason": "正常回答"},
            ),
            ResponseLog(
                session_id=session.id,
                draft_answer="为了继续处理你的问题，请补充更具体的信息。",
                final_answer="为了继续处理你的问题，请补充更具体的信息。",
                confidence=Decimal("0.30"),
                action="clarify",
                extra_metadata={
                    "scenario": "product_qa",
                    "decision_reason": "当前命中的知识主题与用户问题不一致，避免直接回答。",
                },
            ),
        ]
    )
    db.add_all(
        [
            RetrievalLog(
                session_id=session.id,
                query="优惠券用了以后退款金额怎么算？",
                normalized_query="优惠券用了以后退款金额怎么算？",
                intent="campaign",
                filters={},
                extra_metadata={"decision_reason": "正常回答"},
                retrieval_confidence=Decimal("0.95"),
                retrieval_reason="knowledge_base_lookup",
            ),
            RetrievalLog(
                session_id=session.id,
                query="蓝牙耳机进水了 能修吗",
                normalized_query="蓝牙耳机进水了 能修吗",
                intent="product",
                filters={},
                extra_metadata={
                    "decision_reason": "当前命中的知识主题与用户问题不一致，避免直接回答。"
                },
                retrieval_confidence=Decimal("0.96"),
                retrieval_reason="knowledge_base_lookup",
            ),
        ]
    )
    db.commit()
    return session


def _make_result(
    *,
    action: str,
    answer: str,
    scenario: str = "product_qa",
    decision_reason: str = "命中知识《蓝牙耳机保修说明》，生成回复。",
    answer_alignment: str | None = "aligned",
) -> SimpleNamespace:
    return SimpleNamespace(
        response=SimpleNamespace(action=action, answer=answer),
        state_snapshot={
            "conversation_stage": "resolving",
            "intent": "product",
            "scenario": scenario,
            "resolved_facts": {},
            "slots": {},
            "missing_slots": [],
            "last_decision": action,
            "last_tool_results": [],
            "extra_metadata": {
                "answer_alignment": answer_alignment,
            },
        },
        intent="product",
        scenario=scenario,
        decision_reason=decision_reason,
        risk_level="low",
    )


def test_scan_off_topic_replay_candidates_returns_improved_turn(monkeypatch) -> None:
    db = _make_test_session()
    session = _seed_problem_session(db)
    results = [
        _make_result(action="reply", answer="新的优惠券回复"),
        _make_result(
            action="reply",
            answer="进水不在免费保修范围内，需要转付费检测。",
        ),
    ]

    def fake_run_chat_workflow(*args, **kwargs):  # noqa: ANN002, ANN003
        return results.pop(0)

    monkeypatch.setattr(history_replay_service, "run_chat_workflow", fake_run_chat_workflow)

    comparisons = history_replay_service.scan_off_topic_replay_candidates(
        db,
        tenant_id=session.tenant_id,
        scan_limit=10,
        improved_only=True,
    )

    assert len(comparisons) == 1
    assert comparisons[0].session_id == session.id
    assert comparisons[0].replay_action == "reply"
    assert comparisons[0].improved is True


def test_replay_session_keeps_original_assistant_context_and_user_id(monkeypatch) -> None:
    db = _make_test_session()
    session = _seed_problem_session(db)
    captured_requests = []
    results = [
        _make_result(action="reply", answer="新的优惠券回复"),
        _make_result(
            action="reply",
            answer="进水不在免费保修范围内，需要转付费检测。",
        ),
    ]

    def fake_run_chat_workflow(db_arg, tenant_id, request, *, persisted_state):  # noqa: ANN001
        captured_requests.append(
            {
                "tenant_id": tenant_id,
                "user_id": request.user_id,
                "recent_messages": [item.model_dump() for item in request.context.recent_messages],
                "persisted_state": dict(persisted_state),
            }
        )
        return results.pop(0)

    monkeypatch.setattr(history_replay_service, "run_chat_workflow", fake_run_chat_workflow)

    report = history_replay_service.replay_session(db, session.id)

    assert len(report.comparisons) == 1
    assert captured_requests[0]["recent_messages"] == []
    assert captured_requests[1]["user_id"] == "user-123"
    assert captured_requests[1]["recent_messages"] == [
        {"role": "user", "content": "优惠券用了以后退款金额怎么算？"},
        {"role": "assistant", "content": "旧的优惠券回复"},
    ]
