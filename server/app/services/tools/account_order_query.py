from __future__ import annotations


def query_account_orders(arguments: dict[str, object]) -> dict[str, object]:
    account_user_id = str(arguments.get("account_user_id") or "").strip()
    phone_suffix = str(arguments.get("phone_suffix") or "").strip()

    if not account_user_id and not phone_suffix:
        return {
            "status": "empty",
            "data": {},
            "error_code": "missing_account_lookup_key",
            "error_message": "account_user_id or phone_suffix is required.",
        }

    if phone_suffix == "0000":
        return {
            "status": "empty",
            "data": {
                "orders": [],
                "unsigned_count": 0,
            },
            "error_code": None,
            "error_message": None,
        }

    orders = [
        {
            "order_id": "A20260625001",
            "product_name": "蓝牙耳机 Pro",
            "shipping_status": "待签收",
            "latest_node": "已到达上海浦东营业部，等待派送",
            "estimated_delivery": "2026-06-26",
        },
        {
            "order_id": "A20260625018",
            "product_name": "USB-C 扩展坞",
            "shipping_status": "运输中",
            "latest_node": "已从苏州分拨中心发出",
            "estimated_delivery": "2026-06-27",
        },
    ]

    return {
        "status": "success",
        "data": {
            "orders": orders,
            "unsigned_count": len(orders),
        },
        "error_code": None,
        "error_message": None,
    }

