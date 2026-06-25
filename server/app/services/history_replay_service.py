from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.chat import MessageRecord, ResponseLog, RetrievalLog, SessionRecord
from app.schemas.chat import ChatContext, ChatContextMessage, ChatRequest
from app.services.agent_workflow import run_chat_workflow

_GENERIC_CLARIFY_ANSWER = "为了继续处理你的问题，请补充更具体的信息。"
_OFF_TOPIC_REASON_FRAGMENT = "主题与用户问题不一致"


@dataclass(slots=True)
class HistoricalReplayTurnComparison:
    session_id: UUID
    tenant_id: UUID
    turn_index: int
    user_message_order: int
    user_message: str
    original_action: str | None
    replay_action: str
    original_scenario: str | None
    replay_scenario: str | None
    original_decision_reason: str | None
    replay_decision_reason: str | None
    original_answer: str | None
    replay_answer: str
    replay_answer_alignment: str | None
    improved: bool

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["session_id"] = str(self.session_id)
        payload["tenant_id"] = str(self.tenant_id)
        return payload


@dataclass(slots=True)
class HistoricalReplayReport:
    session_id: UUID
    tenant_id: UUID
    comparisons: list[HistoricalReplayTurnComparison]
    replayed_at: datetime

    def to_dict(self) -> dict[str, object]:
        return {
            "session_id": str(self.session_id),
            "tenant_id": str(self.tenant_id),
            "replayed_at": self.replayed_at.isoformat(),
            "comparisons": [item.to_dict() for item in self.comparisons],
        }


@dataclass(slots=True)
class _SessionTurn:
    turn_index: int
    user_message: MessageRecord
    assistant_message: MessageRecord | None
    response_log: ResponseLog | None
    retrieval_log: RetrievalLog | None


def scan_off_topic_replay_candidates(
    db: Session,
    *,
    tenant_id: UUID | None = None,
    scan_limit: int = 100,
    improved_only: bool = True,
) -> list[HistoricalReplayTurnComparison]:
    sessions = _load_sessions(db, tenant_id=tenant_id, scan_limit=scan_limit)
    comparisons: list[HistoricalReplayTurnComparison] = []

    for session in sessions:
        report = replay_session(db, session.id)
        for item in report.comparisons:
            if improved_only and not item.improved:
                continue
            comparisons.append(item)

    return comparisons


def replay_session(db: Session, session_id: UUID) -> HistoricalReplayReport:
    session = _load_session(db, session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found.")

    turns = _build_session_turns(session)
    comparisons: list[HistoricalReplayTurnComparison] = []
    persisted_state: dict[str, object] = {}
    recent_messages: list[ChatContextMessage] = []

    for turn in turns:
        request = ChatRequest(
            session_id=session.id,
            user_id=session.user_id,
            channel=session.channel,
            message=turn.user_message.content,
            context=ChatContext(recent_messages=recent_messages[-6:]),
        )
        result = run_chat_workflow(
            db,
            session.tenant_id,
            request,
            persisted_state=persisted_state,
        )

        if _is_off_topic_clarify_turn(turn):
            comparisons.append(
                HistoricalReplayTurnComparison(
                    session_id=session.id,
                    tenant_id=session.tenant_id,
                    turn_index=turn.turn_index,
                    user_message_order=turn.user_message.message_order,
                    user_message=turn.user_message.content,
                    original_action=(
                        turn.response_log.action if turn.response_log is not None else None
                    ),
                    replay_action=result.response.action,
                    original_scenario=_read_extra_field(turn.response_log, "scenario"),
                    replay_scenario=result.scenario,
                    original_decision_reason=_resolve_original_decision_reason(turn),
                    replay_decision_reason=result.decision_reason,
                    original_answer=(
                        turn.response_log.final_answer if turn.response_log is not None else None
                    ),
                    replay_answer=result.response.answer,
                    replay_answer_alignment=_read_state_field(
                        result.state_snapshot,
                        "answer_alignment",
                    ),
                    improved=_is_improved(turn, result),
                )
            )

        persisted_state = dict(result.state_snapshot)
        recent_messages.append(
            ChatContextMessage(role="user", content=turn.user_message.content)
        )
        if turn.assistant_message is not None:
            recent_messages.append(
                ChatContextMessage(role="assistant", content=turn.assistant_message.content)
            )

    return HistoricalReplayReport(
        session_id=session.id,
        tenant_id=session.tenant_id,
        comparisons=comparisons,
        replayed_at=datetime.now(UTC),
    )


def _load_sessions(
    db: Session,
    *,
    tenant_id: UUID | None,
    scan_limit: int,
) -> list[SessionRecord]:
    statement = (
        select(SessionRecord)
        .options(
            selectinload(SessionRecord.messages),
            selectinload(SessionRecord.response_logs),
            selectinload(SessionRecord.retrieval_logs),
        )
        .order_by(SessionRecord.updated_at.desc())
        .limit(scan_limit)
    )
    if tenant_id is not None:
        statement = statement.where(SessionRecord.tenant_id == tenant_id)
    return list(db.scalars(statement).all())


def _load_session(db: Session, session_id: UUID) -> SessionRecord | None:
    statement = (
        select(SessionRecord)
        .where(SessionRecord.id == session_id)
        .options(
            selectinload(SessionRecord.messages),
            selectinload(SessionRecord.response_logs),
            selectinload(SessionRecord.retrieval_logs),
        )
    )
    return db.scalars(statement).first()


def _build_session_turns(session: SessionRecord) -> list[_SessionTurn]:
    messages = sorted(session.messages, key=lambda item: item.message_order)
    user_messages = [item for item in messages if item.role == "user"]
    assistant_messages = [item for item in messages if item.role == "assistant"]
    response_logs = sorted(session.response_logs, key=lambda item: item.created_at)
    retrieval_logs = sorted(session.retrieval_logs, key=lambda item: item.created_at)

    turns: list[_SessionTurn] = []
    for index, user_message in enumerate(user_messages, start=1):
        assistant_message = (
            assistant_messages[index - 1] if index - 1 < len(assistant_messages) else None
        )
        response_log = response_logs[index - 1] if index - 1 < len(response_logs) else None
        retrieval_log = retrieval_logs[index - 1] if index - 1 < len(retrieval_logs) else None
        turns.append(
            _SessionTurn(
                turn_index=index,
                user_message=user_message,
                assistant_message=assistant_message,
                response_log=response_log,
                retrieval_log=retrieval_log,
            )
        )
    return turns


def _is_off_topic_clarify_turn(turn: _SessionTurn) -> bool:
    response_log = turn.response_log
    if response_log is None or response_log.action != "clarify":
        return False

    decision_reason = _resolve_original_decision_reason(turn)
    if _OFF_TOPIC_REASON_FRAGMENT in decision_reason:
        return True

    return response_log.final_answer.strip() == _GENERIC_CLARIFY_ANSWER


def _resolve_original_decision_reason(turn: _SessionTurn) -> str:
    response_reason = _read_extra_field(turn.response_log, "decision_reason")
    if response_reason:
        return response_reason

    retrieval_log = turn.retrieval_log
    if retrieval_log is None:
        return ""
    return str((retrieval_log.extra_metadata or {}).get("decision_reason") or "")


def _read_extra_field(response_log: ResponseLog | None, field: str) -> str | None:
    if response_log is None:
        return None
    value = (response_log.extra_metadata or {}).get(field)
    return str(value) if value is not None else None


def _read_state_field(state_snapshot: dict[str, object], field: str) -> str | None:
    extra_metadata = dict(state_snapshot.get("extra_metadata") or {})
    value = extra_metadata.get(field)
    return str(value) if value is not None else None


def _is_improved(turn: _SessionTurn, result: SimpleNamespace | object) -> bool:
    original_reason = _resolve_original_decision_reason(turn)
    original_answer = turn.response_log.final_answer if turn.response_log is not None else ""
    replay_action = str(getattr(result.response, "action", "clarify"))
    replay_answer = str(getattr(result.response, "answer", "") or "")
    replay_reason = str(getattr(result, "decision_reason", "") or "")

    if replay_action == "reply":
        return True

    if (
        _OFF_TOPIC_REASON_FRAGMENT in original_reason
        and _OFF_TOPIC_REASON_FRAGMENT not in replay_reason
    ):
        return True

    return original_answer.strip() == _GENERIC_CLARIFY_ANSWER and replay_answer != original_answer
