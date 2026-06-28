from __future__ import annotations

from typing import Any

TOOL_PLAN_POLICIES: dict[str, dict[str, Any]] = {
    "account_order_list_lookup": {
        "tool_name": "query_account_orders",
        "argument_fields": ("account_user_id", "phone_suffix"),
        "reason": "查询账号下待签收订单列表",
        "timeout_ms": 3000,
        "max_retries": 1,
        "fallback_action": "handoff",
    },
    "order_tracking": {
        "tool_name": "query_logistics",
        "argument_fields": ("order_id", "tracking_no"),
        "reason": "查询订单实时物流轨迹",
        "timeout_ms": 3000,
        "max_retries": 1,
        "fallback_action": "handoff",
    },
    "refund_progress": {
        "tool_name": "query_refund",
        "argument_fields": ("refund_id", "order_id"),
        "reason": "查询退款处理进度",
        "timeout_ms": 3000,
        "max_retries": 1,
        "fallback_action": "handoff",
    },
    "after_sales_progress": {
        "tool_name": "query_after_sales_case",
        "argument_fields": ("after_sales_case_id", "order_id"),
        "reason": "查询售后处理进度",
        "timeout_ms": 3000,
        "max_retries": 1,
        "fallback_action": "handoff",
    },
}


def build_tool_call(
    scenario: str,
    *,
    resolved_facts: dict[str, object] | None = None,
) -> dict[str, object] | None:
    policy = TOOL_PLAN_POLICIES.get(scenario)
    if policy is None:
        return None

    facts = resolved_facts or {}
    return {
        "tool_name": policy["tool_name"],
        "arguments": {
            field: facts.get(field)
            for field in policy["argument_fields"]
        },
        "reason": policy["reason"],
        "timeout_ms": policy["timeout_ms"],
        "max_retries": policy["max_retries"],
        "fallback_action": policy["fallback_action"],
    }
