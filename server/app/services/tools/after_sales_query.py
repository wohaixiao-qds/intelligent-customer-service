from __future__ import annotations


def query_after_sales_case(arguments: dict[str, object]) -> dict[str, object]:
    after_sales_case_id = str(arguments.get("after_sales_case_id") or "").strip()
    order_id = str(arguments.get("order_id") or "").strip()

    if not after_sales_case_id and not order_id:
        return {
            "status": "empty",
            "data": {},
            "error_code": "missing_after_sales_lookup_key",
            "error_message": "after_sales_case_id or order_id is required.",
        }

    lookup_key = after_sales_case_id or order_id
    return {
        "status": "success",
        "data": {
            "lookup_key": lookup_key,
            "case_status": "processing",
            "case_type": "维修",
            "latest_node": "售后单已审核通过，等待检测",
            "next_step": "检测完成后会继续更新维修或换货处理结果。",
        },
        "error_code": None,
        "error_message": None,
    }
