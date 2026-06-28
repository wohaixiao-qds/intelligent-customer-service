from __future__ import annotations

import re

from app.services.agents.continuity import infer_task_card_from_persisted_state
from app.services.agents.state import AgentState
from app.services.query_rewrite import normalize_query

_ORDER_ID_PATTERNS = (
    re.compile(r"(?:订单号|订单)\s*[:：]?\s*([A-Za-z0-9_-]{4,32})"),
    re.compile(r"\b([A-Z]{1,4}\d{4,20})\b"),
)
_REFUND_ID_PATTERNS = (
    re.compile(r"(?:退款单号|退款单)\s*[:：]?\s*([A-Za-z0-9_-]{4,32})"),
    re.compile(r"\b(R[A-Z0-9_-]{5,32})\b"),
)
_AFTER_SALES_CASE_ID_PATTERNS = (
    re.compile(r"(?:售后单号|售后单|维修单号)\s*[:：]?\s*([A-Za-z0-9_-]{4,32})"),
    re.compile(r"\b(AS[A-Z0-9_-]{5,32})\b"),
)
_PHONE_SUFFIX_PATTERN = re.compile(r"(?:手机号后四位|尾号|后四位)\s*[:：]?\s*(\d{4})")
_TRACKING_NO_PATTERN = re.compile(r"(?:运单号|快递单号|物流单号)\s*[:：]?\s*([A-Za-z0-9_-]{6,32})")
_AFTER_SALES_TYPE_PATTERNS = {
    "退货": re.compile(r"退货"),
    "换货": re.compile(r"换货"),
    "维修": re.compile(r"维修"),
}
_AFTER_SALES_DESCRIPTION_NOISE_PATTERNS = (
    re.compile(r"(?:订单号|订单|售后单号|售后单|维修单号)\s*[:：]?\s*[A-Za-z0-9_-]{4,32}"),
    re.compile(r"(?:退款单号|退款单)\s*[:：]?\s*[A-Za-z0-9_-]{4,32}"),
    re.compile(r"\b(?:AS[A-Z0-9_-]{5,32}|R[A-Z0-9_-]{5,32}|[A-Z]{1,4}\d{4,20})\b"),
    re.compile(r"(帮我|给我|我要|我想|麻烦|请|发起|申请|安排|处理)"),
    re.compile(r"(售后|退货|换货|维修|补件|补发)"),
    re.compile(r"(一下|一下子|下|看看|查查|查询|帮忙)"),
    re.compile(r"[，,。；;：:\s]+"),
)


def build_context(state: AgentState) -> AgentState:
    request = state["request"]
    persisted_state = state.get("persisted_state", {})
    recent_messages = [
        {"role": item.role, "content": item.content}
        for item in request.context.recent_messages[-6:]
    ]
    normalized_query = normalize_query(request.message)
    slots = dict(persisted_state.get("slots") or {})
    resolved_facts = dict(persisted_state.get("resolved_facts") or {})
    _sanitize_persisted_facts(slots, resolved_facts)
    extracted_slots = _extract_slots(normalized_query)

    request_user_id = str(request.user_id or "").strip()
    if request_user_id:
        slots["account_user_id"] = {
            "value": request_user_id,
            "source": "session",
            "confidence": 1.0,
        }
        resolved_facts["account_user_id"] = request_user_id

    for key, value in extracted_slots.items():
        slots[key] = {"value": value, "source": "message", "confidence": 0.9}
        resolved_facts[key] = value

    missing_slots = [
        item
        for item in list(persisted_state.get("missing_slots") or [])
        if item not in extracted_slots
    ]
    conversation_stage = _resolve_conversation_stage(
        persisted_stage=str(persisted_state.get("conversation_stage") or "new"),
        recent_messages=recent_messages,
        missing_slots=missing_slots,
    )
    task_card = infer_task_card_from_persisted_state(
        persisted_state=persisted_state,
        resolved_facts=resolved_facts,
        missing_slots=missing_slots,
    )

    return {
        "raw_query": request.message,
        "normalized_query": normalized_query,
        "recent_messages": recent_messages,
        "conversation_stage": conversation_stage,
        "resolved_facts": resolved_facts,
        "slots": slots,
        "missing_slots": missing_slots,
        "task_card": task_card,
        "continuity_mode": str(task_card.get("continuity_mode") or "new_task"),
    }


def _extract_slots(query: str) -> dict[str, str]:
    slots: dict[str, str] = {}

    for pattern in _REFUND_ID_PATTERNS:
        match = pattern.search(query)
        if match:
            slots["refund_id"] = match.group(1)
            break

    for pattern in _AFTER_SALES_CASE_ID_PATTERNS:
        match = pattern.search(query)
        if match:
            slots["after_sales_case_id"] = match.group(1)
            break

    for pattern in _ORDER_ID_PATTERNS:
        match = pattern.search(query)
        if not match:
            continue
        candidate = match.group(1)
        if candidate == slots.get("refund_id"):
            continue
        if candidate == slots.get("after_sales_case_id"):
            continue
        slots["order_id"] = candidate
        break

    phone_suffix_match = _PHONE_SUFFIX_PATTERN.search(query)
    if phone_suffix_match:
        slots["phone_suffix"] = phone_suffix_match.group(1)

    tracking_no_match = _TRACKING_NO_PATTERN.search(query)
    if tracking_no_match:
        slots["tracking_no"] = tracking_no_match.group(1)

    for after_sales_type, pattern in _AFTER_SALES_TYPE_PATTERNS.items():
        if pattern.search(query):
            slots["after_sales_type"] = after_sales_type
            break

    issue_description = _extract_after_sales_issue_description(query, slots)
    if issue_description:
        slots["issue_description"] = issue_description

    return slots


def _extract_after_sales_issue_description(
    query: str,
    slots: dict[str, str],
) -> str | None:
    has_after_sales_context = bool(slots.get("after_sales_type")) or any(
        keyword in query for keyword in ("售后", "退货", "换货", "维修", "补件", "补发")
    )
    if not has_after_sales_context:
        return None

    candidate = query
    for pattern in _AFTER_SALES_DESCRIPTION_NOISE_PATTERNS:
        candidate = pattern.sub(" ", candidate)

    candidate = re.sub(r"\s+", " ", candidate).strip(" ，,。；;：:")
    if len(candidate) < 4:
        return None

    generic_phrases = {
        "怎么弄",
        "怎么办",
        "怎么处理",
        "处理",
        "申请",
        "售后",
    }
    if candidate in generic_phrases:
        return None

    return candidate


def _sanitize_persisted_facts(
    slots: dict[str, object],
    resolved_facts: dict[str, object],
) -> None:
    refund_id = str(resolved_facts.get("refund_id") or "").strip()
    order_id = str(resolved_facts.get("order_id") or "").strip()
    if not refund_id or not order_id:
        return
    if refund_id != order_id:
        return

    resolved_facts.pop("order_id", None)
    slots.pop("order_id", None)


def _resolve_conversation_stage(
    *,
    persisted_stage: str,
    recent_messages: list[dict[str, str]],
    missing_slots: list[str],
) -> str:
    if missing_slots:
        return "clarifying"
    if recent_messages:
        return "resolving"
    if persisted_stage in {"clarifying", "resolving", "handoff"}:
        return persisted_stage
    return "new"
