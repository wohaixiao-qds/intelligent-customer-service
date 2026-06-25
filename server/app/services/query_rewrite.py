from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.policies.rules import (
    DEFAULT_INTENT_CONFIDENCE,
    DEFAULT_UNKNOWN_CONFIDENCE,
    INTENT_RULES,
    SCENARIO_RULES,
)

IntentType = Literal["product", "policy", "campaign", "sop", "transaction", "unknown"]


@dataclass(slots=True)
class QueryRewriteResult:
    raw_query: str
    normalized_query: str
    intent: IntentType
    category_hint: str | None
    scenario: str
    intent_confidence: float


def rewrite_query(query: str) -> QueryRewriteResult:
    normalized_query = normalize_query(query)
    intent, category_hint = detect_intent(normalized_query)
    scenario = detect_scenario(intent, normalized_query)
    intent, category_hint = align_intent_with_scenario(intent, category_hint, scenario)
    confidence = detect_confidence(intent, scenario)
    return QueryRewriteResult(
        raw_query=query,
        normalized_query=normalized_query,
        intent=intent,
        category_hint=category_hint,
        scenario=scenario,
        intent_confidence=confidence,
    )


def normalize_query(text: str) -> str:
    normalized = " ".join(text.strip().split())
    return normalized.lower() if normalized.isascii() else normalized


def detect_intent(message: str) -> tuple[IntentType, str | None]:
    for rule in INTENT_RULES:
        if any(keyword in message for keyword in rule["keywords"]):
            return rule["intent"], rule["category"]

    return "unknown", None


def detect_scenario(intent: IntentType, message: str) -> str:
    for rule in SCENARIO_RULES:
        if any(keyword in message for keyword in rule["keywords"]):
            return rule["scenario"]
    if looks_like_account_order_list_query(message):
        return "account_order_list_lookup"
    return f"{intent}_qa"


def detect_confidence(intent: IntentType, scenario: str) -> float:
    for rule in SCENARIO_RULES:
        if rule["scenario"] == scenario:
            return float(rule["confidence"])
    if intent != "unknown":
        return DEFAULT_INTENT_CONFIDENCE
    return DEFAULT_UNKNOWN_CONFIDENCE


def align_intent_with_scenario(
    intent: IntentType, category_hint: str | None, scenario: str
) -> tuple[IntentType, str | None]:
    if scenario in {"order_tracking", "account_order_list_lookup", "refund_progress"}:
        return "transaction", None
    return intent, category_hint


def looks_like_account_order_list_query(message: str) -> bool:
    if "订单" not in message:
        return False

    explicit_patterns = (
        "我现在有哪些订单",
        "我有哪些订单",
        "账号下有哪些订单",
        "名下有哪些订单",
        "有哪些未签收订单",
        "有哪些未签收的订单",
        "未签收的订单",
        "待签收的订单",
        "订单列表",
    )
    if any(pattern in message for pattern in explicit_patterns):
        return True

    account_scope_cues = ("我账号", "账号下", "名下")
    list_cues = ("哪些", "列表", "全部", "所有")
    status_cues = ("未签收", "待签收")

    has_account_scope = any(cue in message for cue in account_scope_cues)
    has_list = any(cue in message for cue in list_cues)
    has_status = any(cue in message for cue in status_cues)
    return has_account_scope and (has_list or has_status)
