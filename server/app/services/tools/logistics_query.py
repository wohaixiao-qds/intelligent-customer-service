from __future__ import annotations


def query_logistics(arguments: dict[str, object]) -> dict[str, object]:
    order_id = str(arguments.get("order_id") or "").strip()
    tracking_no = str(arguments.get("tracking_no") or "").strip()

    if not order_id and not tracking_no:
        return {
            "status": "empty",
            "data": {},
            "error_code": "missing_lookup_key",
            "error_message": "order_id or tracking_no is required.",
        }

    lookup_key = order_id or tracking_no
    return {
        "status": "success",
        "data": {
            "lookup_key": lookup_key,
            "shipping_status": "in_transit",
            "latest_node": "已到达上海转运中心",
            "estimated_delivery": "2026-06-25",
        },
        "error_code": None,
        "error_message": None,
    }
