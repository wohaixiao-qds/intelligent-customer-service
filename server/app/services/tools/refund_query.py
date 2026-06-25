from __future__ import annotations


def query_refund(arguments: dict[str, object]) -> dict[str, object]:
    refund_id = str(arguments.get("refund_id") or "").strip()
    order_id = str(arguments.get("order_id") or "").strip()

    if not refund_id and not order_id:
        return {
            "status": "empty",
            "data": {},
            "error_code": "missing_refund_lookup_key",
            "error_message": "refund_id or order_id is required.",
        }

    lookup_key = refund_id or order_id
    return {
        "status": "success",
        "data": {
            "lookup_key": lookup_key,
            "refund_status": "processing",
            "refund_amount": "199.00",
            "latest_node": "退款审核通过，等待原路退回",
        },
        "error_code": None,
        "error_message": None,
    }
