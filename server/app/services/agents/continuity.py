from __future__ import annotations

from typing import Literal

ContinuityMode = Literal["new_task", "task_continue", "memory_recall"]
MemoryRecallTarget = Literal[
    "order_id",
    "refund_id",
    "after_sales_case_id",
    "after_sales_type",
    "issue_description",
    "missing_slots",
    "current_task",
]

_AFTER_SALES_SCENARIOS = {
    "after_sales_apply",
    "after_sales_progress",
    "complaint_escalation",
}
_TRANSACTION_SCENARIOS = {
    "order_tracking",
    "account_order_list_lookup",
    "refund_progress",
}
_FOLLOWUP_RECALL_CUES = (
    "刚才",
    "刚刚",
    "上一条",
    "上一个",
    "你刚才",
    "我刚才",
)
_FACT_RECALL_CUES = (
    "是多少",
    "是什么",
    "是啥",
    "是哪一个",
)
_CURRENT_TASK_CUES = (
    "现在在处理什么",
    "当前在处理什么",
    "我们现在在处理什么",
    "现在处理到哪了",
    "说到哪了",
    "进行到哪了",
)
_MISSING_SLOT_CUES = (
    "还缺什么",
    "缺什么信息",
    "还要补什么",
    "需要补什么",
    "让我补什么",
    "你刚才让我补什么",
)
_SLOT_LABELS = {
    "order_id": "订单号",
    "refund_id": "退款单号",
    "after_sales_case_id": "售后单号",
    "after_sales_type": "售后类型",
    "issue_description": "问题描述",
    "phone_suffix": "手机号后四位",
    "tracking_no": "物流单号",
}


def build_task_card(
    *,
    scenario: str | None,
    category_hint: str | None,
    resolved_facts: dict[str, object] | None,
    missing_slots: list[str] | None,
    continuity_mode: ContinuityMode = "new_task",
    existing: dict[str, object] | None = None,
) -> dict[str, object]:
    existing = existing or {}
    scenario_value = str(scenario or existing.get("scenario") or "unknown_qa")
    domain = _resolve_domain(
        scenario=scenario_value,
        category_hint=category_hint,
        existing=existing,
        resolved_facts=resolved_facts or {},
    )
    missing = [str(item) for item in (missing_slots or existing.get("missing_slots") or []) if item]
    known_facts = _resolve_known_facts(resolved_facts or {}, existing=existing)
    status = _resolve_status(
        scenario=scenario_value,
        missing_slots=missing,
        continuity_mode=continuity_mode,
    )
    return {
        "domain": domain,
        "scenario": scenario_value,
        "status": status,
        "known_facts": known_facts,
        "missing_slots": missing,
        "continuity_mode": continuity_mode,
    }


def detect_memory_recall_target(
    message: str,
    *,
    resolved_facts: dict[str, object] | None,
    task_card: dict[str, object] | None,
) -> MemoryRecallTarget | None:
    resolved_facts = resolved_facts or {}
    task_card = task_card or {}
    normalized = message.strip()

    if any(cue in normalized for cue in _CURRENT_TASK_CUES):
        return "current_task"
    if any(cue in normalized for cue in _MISSING_SLOT_CUES):
        return "missing_slots"

    has_recall_cue = any(cue in normalized for cue in _FOLLOWUP_RECALL_CUES)
    wants_fact_recall = has_recall_cue or any(cue in normalized for cue in _FACT_RECALL_CUES)
    if "订单号" in normalized and wants_fact_recall:
        return "order_id"
    if "退款单号" in normalized and wants_fact_recall:
        return "refund_id"
    if any(cue in normalized for cue in ("售后单号", "维修单号")) and wants_fact_recall:
        return "after_sales_case_id"
    if any(cue in normalized for cue in ("售后类型", "申请类型", "退货还是换货还是维修")) and wants_fact_recall:
        return "after_sales_type"
    if any(cue in normalized for cue in ("问题描述", "具体问题", "故障现象")) and wants_fact_recall:
        return "issue_description"

    if task_card and has_recall_cue and "处理" in normalized:
        return "current_task"
    return None


def build_memory_recall_answer(
    *,
    target: str | None,
    resolved_facts: dict[str, object] | None,
    missing_slots: list[str] | None,
    task_card: dict[str, object] | None,
) -> str:
    facts = resolved_facts or {}
    missing = [str(item) for item in (missing_slots or []) if item]
    task_card = task_card or {}

    if target == "order_id":
        order_id = str(facts.get("order_id") or "").strip()
        if order_id:
            return f"你刚才提供的订单号是 {order_id}。"
        return "我这边还没有稳定记录到订单号，你可以再发一次订单号给我。"

    if target == "refund_id":
        refund_id = str(facts.get("refund_id") or "").strip()
        if refund_id:
            return f"你刚才提供的退款单号是 {refund_id}。"
        return "我这边还没有稳定记录到退款单号，你可以再发一次退款单号给我。"

    if target == "after_sales_case_id":
        case_id = str(facts.get("after_sales_case_id") or "").strip()
        if case_id:
            return f"你刚才提供的售后单号是 {case_id}。"
        return "我这边还没有稳定记录到售后单号，你可以再发一次售后单号给我。"

    if target == "after_sales_type":
        after_sales_type = str(facts.get("after_sales_type") or "").strip()
        if after_sales_type:
            return f"你刚才确认的售后类型是 {after_sales_type}。"
        return "我这边还没有确认你要申请的是退货、换货还是维修，你可以直接告诉我。"

    if target == "issue_description":
        issue_description = str(facts.get("issue_description") or "").strip()
        if issue_description:
            return f"你刚才描述的问题是：{issue_description}。"
        return "我这边还没有记录到明确的问题描述，你可以再补充一下商品当前的故障或破损情况。"

    if target == "missing_slots":
        if missing:
            return f"我刚才还需要你补充这些信息：{'、'.join(_slot_label(item) for item in missing)}。"
        return "当前我这边没有待补充的关键槽位，可以继续往下一步处理。"

    if target == "current_task":
        scenario = str(task_card.get("scenario") or "")
        missing_slots_text = f"；当前还缺：{'、'.join(missing)}" if missing else ""
        if scenario == "after_sales_apply":
            return f"我们当前正在整理售后申请{missing_slots_text}。"
        if scenario == "after_sales_progress":
            return "我们当前正在跟进这笔售后的处理进度。"
        if scenario == "order_tracking":
            return "我们当前正在查询这笔订单的物流或签收进度。"
        if scenario == "refund_progress":
            return "我们当前正在查询这笔退款的处理进度。"
        if scenario == "account_order_list_lookup":
            return "我们当前正在确认你账号下的订单列表查询条件。"
        return "我们当前正在继续处理你刚才提到的问题。"

    if missing:
        return f"我当前已经记录了部分信息，还需要你补充：{'、'.join(_slot_label(item) for item in missing)}。"
    return "我这边已经接上当前会话了，你可以继续告诉我下一步想处理什么。"


def infer_task_card_from_persisted_state(
    *,
    persisted_state: dict[str, object],
    resolved_facts: dict[str, object] | None,
    missing_slots: list[str] | None,
) -> dict[str, object]:
    extra_metadata = dict(persisted_state.get("extra_metadata") or {})
    existing = dict(extra_metadata.get("task_card") or {})
    return build_task_card(
        scenario=str(persisted_state.get("scenario") or existing.get("scenario") or "unknown_qa"),
        category_hint=_category_hint_from_domain(str(existing.get("domain") or "")),
        resolved_facts=resolved_facts,
        missing_slots=missing_slots,
        continuity_mode=existing.get("continuity_mode") or "new_task",
        existing=existing,
    )


def _resolve_domain(
    *,
    scenario: str,
    category_hint: str | None,
    existing: dict[str, object],
    resolved_facts: dict[str, object],
) -> str:
    if category_hint == "after_sales" or scenario in _AFTER_SALES_SCENARIOS:
        return "after_sales"
    if scenario in _TRANSACTION_SCENARIOS:
        return "transaction"
    if str(existing.get("domain") or "").strip():
        return str(existing["domain"])
    if any(resolved_facts.get(key) for key in ("after_sales_case_id", "after_sales_type")):
        return "after_sales"
    if any(resolved_facts.get(key) for key in ("order_id", "refund_id", "tracking_no")):
        return "transaction"
    return ""


def _resolve_known_facts(
    resolved_facts: dict[str, object],
    *,
    existing: dict[str, object],
) -> dict[str, str]:
    existing_facts = dict(existing.get("known_facts") or {})
    known_facts = {
        key: str(value)
        for key, value in existing_facts.items()
        if str(value).strip()
    }
    for key in (
        "order_id",
        "refund_id",
        "after_sales_case_id",
        "tracking_no",
        "phone_suffix",
        "after_sales_type",
        "issue_description",
    ):
        value = str(resolved_facts.get(key) or "").strip()
        if value:
            known_facts[key] = value
    return known_facts


def _resolve_status(
    *,
    scenario: str,
    missing_slots: list[str],
    continuity_mode: ContinuityMode,
) -> str:
    if continuity_mode == "memory_recall":
        return "memory_recall"
    if missing_slots:
        return "collecting_slots"
    if scenario in {"after_sales_progress", "order_tracking", "refund_progress"}:
        return "query_ready"
    if scenario == "after_sales_apply":
        return "ready"
    if scenario == "unknown_qa":
        return "undetermined"
    return "in_progress"


def _category_hint_from_domain(domain: str) -> str | None:
    if domain == "after_sales":
        return "after_sales"
    if domain == "transaction":
        return "transaction"
    return None


def _slot_label(slot_name: str) -> str:
    return _SLOT_LABELS.get(slot_name, slot_name)
