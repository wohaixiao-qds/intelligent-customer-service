from __future__ import annotations


def create_ticket_preview(arguments: dict[str, object]) -> dict[str, object]:
    subject = str(arguments.get("subject") or "").strip() or "人工接管"
    return {
        "status": "success",
        "data": {
            "subject": subject,
            "queue_name": str(arguments.get("queue_name") or "after_sales"),
            "preview": True,
        },
        "error_code": None,
        "error_message": None,
    }
