from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import ConversationStateRecord
from app.services.agents.state import PersistedConversationState


def load_conversation_state(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
) -> PersistedConversationState | None:
    record = db.scalars(
        select(ConversationStateRecord).where(
            ConversationStateRecord.tenant_id == tenant_id,
            ConversationStateRecord.session_id == session_id,
        )
    ).first()
    if record is None:
        return None

    return {
        "conversation_stage": record.conversation_stage,
        "intent": record.intent,
        "scenario": record.scenario,
        "resolved_facts": dict(record.resolved_facts or {}),
        "slots": dict(record.slots or {}),
        "missing_slots": list(record.missing_slots or []),
        "last_decision": record.last_decision,
        "last_tool_results": list(record.last_tool_results or []),
        "extra_metadata": dict(record.extra_metadata or {}),
    }


def upsert_conversation_state(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
    *,
    state: PersistedConversationState,
) -> None:
    record = db.scalars(
        select(ConversationStateRecord).where(
            ConversationStateRecord.tenant_id == tenant_id,
            ConversationStateRecord.session_id == session_id,
        )
    ).first()
    if record is None:
        record = ConversationStateRecord(
            tenant_id=tenant_id,
            session_id=session_id,
        )
        db.add(record)

    record.conversation_stage = str(state.get("conversation_stage") or "new")
    record.intent = state.get("intent")
    record.scenario = state.get("scenario")
    record.resolved_facts = dict(state.get("resolved_facts") or {})
    record.slots = dict(state.get("slots") or {})
    record.missing_slots = list(state.get("missing_slots") or [])
    record.last_decision = state.get("last_decision")
    record.last_tool_results = list(state.get("last_tool_results") or [])
    record.extra_metadata = dict(state.get("extra_metadata") or {})
