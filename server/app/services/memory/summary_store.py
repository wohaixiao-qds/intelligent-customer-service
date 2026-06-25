from __future__ import annotations

from typing import TypedDict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import ConversationSummaryRecord, MessageRecord
from app.schemas.chat import ChatContextMessage
from app.services.agents.state import PersistedConversationState

SUMMARY_TRIGGER_MESSAGE_COUNT = 8
SUMMARY_RECENT_MESSAGE_WINDOW = 4
SUMMARY_MAX_ITEMS = 3
SUMMARY_MAX_TEXT_LENGTH = 400


class ConversationSummaryPayload(TypedDict):
    summary_text: str
    summary_metadata: dict[str, object]
    source_message_count: int
    last_message_order: int
    summary_version: int


def load_conversation_summary(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
) -> ConversationSummaryPayload | None:
    record = db.scalars(
        select(ConversationSummaryRecord).where(
            ConversationSummaryRecord.tenant_id == tenant_id,
            ConversationSummaryRecord.session_id == session_id,
        )
    ).first()
    if record is None:
        return None

    return {
        "summary_text": record.summary_text,
        "summary_metadata": dict(record.summary_metadata or {}),
        "source_message_count": int(record.source_message_count or 0),
        "last_message_order": int(record.last_message_order or 0),
        "summary_version": int(record.summary_version or 1),
    }


def refresh_conversation_summary(
    db: Session,
    tenant_id: UUID,
    session_id: UUID,
    *,
    state: PersistedConversationState,
) -> ConversationSummaryPayload | None:
    messages = db.scalars(
        select(MessageRecord)
        .where(MessageRecord.session_id == session_id)
        .order_by(MessageRecord.message_order.asc())
    ).all()
    if len(messages) < SUMMARY_TRIGGER_MESSAGE_COUNT:
        return None

    cutoff_index = len(messages) - SUMMARY_RECENT_MESSAGE_WINDOW
    if cutoff_index <= 0:
        return None

    covered_messages = messages[:cutoff_index]
    last_message_order = int(covered_messages[-1].message_order)
    summary_text = _build_summary_text(covered_messages, state=state)
    summary_metadata = {
        "conversation_stage": state.get("conversation_stage"),
        "intent": state.get("intent"),
        "scenario": state.get("scenario"),
        "resolved_facts": dict(state.get("resolved_facts") or {}),
        "missing_slots": list(state.get("missing_slots") or []),
    }

    record = db.scalars(
        select(ConversationSummaryRecord).where(
            ConversationSummaryRecord.tenant_id == tenant_id,
            ConversationSummaryRecord.session_id == session_id,
        )
    ).first()
    if record is None:
        record = ConversationSummaryRecord(
            tenant_id=tenant_id,
            session_id=session_id,
        )
        db.add(record)
        next_version = 1
    else:
        if last_message_order <= int(record.last_message_order or 0):
            return load_conversation_summary(db, tenant_id, session_id)
        next_version = int(record.summary_version or 0) + 1

    record.summary_text = summary_text
    record.summary_metadata = summary_metadata
    record.source_message_count = len(covered_messages)
    record.last_message_order = last_message_order
    record.summary_version = next_version

    return {
        "summary_text": summary_text,
        "summary_metadata": summary_metadata,
        "source_message_count": len(covered_messages),
        "last_message_order": last_message_order,
        "summary_version": next_version,
    }


def build_summary_context_message(summary: ConversationSummaryPayload) -> ChatContextMessage:
    return ChatContextMessage(
        role="assistant",
        content=f"[对话摘要] {summary['summary_text']}",
    )


def _build_summary_text(
    messages: list[MessageRecord],
    *,
    state: PersistedConversationState,
) -> str:
    user_points = _collect_recent_contents(messages, role="user")
    assistant_points = _collect_recent_contents(messages, role="assistant")
    resolved_facts = dict(state.get("resolved_facts") or {})
    missing_slots = list(state.get("missing_slots") or [])

    parts: list[str] = []
    scenario = state.get("scenario")
    if scenario:
        parts.append(f"当前场景：{scenario}")
    if user_points:
        parts.append(f"用户诉求：{'；'.join(user_points)}")
    if assistant_points:
        parts.append(f"已给回复：{'；'.join(assistant_points)}")
    if resolved_facts:
        fact_items = [f"{key}={value}" for key, value in list(resolved_facts.items())[:4]]
        parts.append(f"已确认信息：{'，'.join(fact_items)}")
    if missing_slots:
        parts.append(f"待补充信息：{'，'.join(missing_slots[:4])}")

    summary = "。".join(parts) if parts else "会话已进行多轮，请结合最近消息继续处理。"
    return summary[:SUMMARY_MAX_TEXT_LENGTH]


def _collect_recent_contents(messages: list[MessageRecord], *, role: str) -> list[str]:
    values: list[str] = []
    for message in reversed(messages):
        if message.role != role:
            continue
        content = " ".join(message.content.split())
        if not content or content in values:
            continue
        values.append(content[:80])
        if len(values) >= SUMMARY_MAX_ITEMS:
            break
    return list(reversed(values))
