from __future__ import annotations


def query_order(arguments: dict[str, object]) -> dict[str, object]:
    order_id = str(arguments.get("order_id") or "").strip()
    if not order_id:
        return {
            "status": "empty",
            "data": {},
            "error_code": "missing_order_id",
            "error_message": "order_id is required.",
        }

    return {
        "status": "success",
        "data": {
            "order_id": order_id,
            "status": "paid",
            "product_name": "蓝牙耳机",
            "created_at": "2026-06-23T10:00:00Z",
        },
        "error_code": None,
        "error_message": None,
    }
