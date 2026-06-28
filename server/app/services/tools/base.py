from __future__ import annotations

from collections.abc import Callable
from time import perf_counter

from app.services.tools.account_order_query import query_account_orders
from app.services.tools.after_sales_query import query_after_sales_case
from app.services.tools.logistics_query import query_logistics
from app.services.tools.order_query import query_order
from app.services.tools.refund_query import query_refund
from app.services.tools.ticket_create import create_ticket_preview

ToolHandler = Callable[[dict[str, object]], dict[str, object]]

_TOOL_REGISTRY: dict[str, ToolHandler] = {
    "query_account_orders": query_account_orders,
    "query_after_sales_case": query_after_sales_case,
    "query_order": query_order,
    "query_logistics": query_logistics,
    "query_refund": query_refund,
    "create_ticket_preview": create_ticket_preview,
}


def execute_tool_calls(
    tool_calls: list[dict[str, object]],
    *,
    default_timeout_ms: int = 3000,
    default_max_retries: int = 0,
) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []

    for tool_call in tool_calls:
        results.append(
            _execute_single_tool_call(
                tool_call,
                default_timeout_ms=default_timeout_ms,
                default_max_retries=default_max_retries,
            )
        )

    return results


def _execute_single_tool_call(
    tool_call: dict[str, object],
    *,
    default_timeout_ms: int,
    default_max_retries: int,
) -> dict[str, object]:
    tool_name = str(tool_call.get("tool_name"))
    arguments = dict(tool_call.get("arguments") or {})
    timeout_ms = int(tool_call.get("timeout_ms") or default_timeout_ms)
    max_retries = int(tool_call.get("max_retries") or default_max_retries)
    fallback_action = str(tool_call.get("fallback_action") or "").strip() or None
    handler = _TOOL_REGISTRY.get(tool_name)

    if handler is None:
        return {
            "tool_name": tool_name,
            "status": "failed",
            "data": {},
            "error_code": "tool_not_found",
            "error_message": f"Tool {tool_name} is not registered.",
            "attempt_count": 1,
            "duration_ms": 0,
            "timeout_ms": timeout_ms,
            "fallback_action": fallback_action,
        }

    attempts = 0
    while attempts <= max_retries:
        attempts += 1
        started_at = perf_counter()
        try:
            result = handler(arguments)
        except Exception as exc:  # pragma: no cover - defensive fallback
            duration_ms = int((perf_counter() - started_at) * 1000)
            if attempts <= max_retries:
                continue
            return {
                "tool_name": tool_name,
                "status": "failed",
                "data": {},
                "error_code": "tool_runtime_error",
                "error_message": str(exc),
                "attempt_count": attempts,
                "duration_ms": duration_ms,
                "timeout_ms": timeout_ms,
                "fallback_action": fallback_action,
            }

        duration_ms = int((perf_counter() - started_at) * 1000)
        if duration_ms > timeout_ms:
            if attempts <= max_retries:
                continue
            return {
                "tool_name": tool_name,
                "status": "timeout",
                "data": {},
                "error_code": "tool_timeout",
                "error_message": f"Tool {tool_name} exceeded timeout budget.",
                "attempt_count": attempts,
                "duration_ms": duration_ms,
                "timeout_ms": timeout_ms,
                "fallback_action": fallback_action,
            }

        normalized = {
            "tool_name": tool_name,
            **result,
            "attempt_count": attempts,
            "duration_ms": duration_ms,
            "timeout_ms": timeout_ms,
            "fallback_action": fallback_action,
        }
        if result.get("status") != "failed" or attempts > max_retries:
            return normalized

    return {
        "tool_name": tool_name,
        "status": "failed",
        "data": {},
        "error_code": "tool_retry_exhausted",
        "error_message": f"Tool {tool_name} exhausted retry budget.",
        "attempt_count": attempts,
        "duration_ms": 0,
        "timeout_ms": timeout_ms,
        "fallback_action": fallback_action,
    }
