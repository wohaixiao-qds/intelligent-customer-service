from app.schemas.chat import ChatContext, ChatContextMessage, ChatRequest
from app.services.agents.context_builder import build_context


def test_build_context_merges_persisted_state_and_extracts_slots() -> None:
    request = ChatRequest(
        message="订单号 A123456，帮我看下物流到哪了",
        context=ChatContext(
            recent_messages=[
                ChatContextMessage(role="assistant", content="请提供订单号。"),
            ]
        ),
    )

    state = build_context(
        {
            "request": request,
            "persisted_state": {
                "conversation_stage": "clarifying",
                "missing_slots": ["order_id"],
                "resolved_facts": {"product_name": "蓝牙耳机"},
                "slots": {"product_name": {"value": "蓝牙耳机", "source": "history"}},
            },
        }
    )

    assert state["conversation_stage"] == "resolving"
    assert state["resolved_facts"]["product_name"] == "蓝牙耳机"
    assert state["resolved_facts"]["order_id"] == "A123456"
    assert state["slots"]["order_id"]["value"] == "A123456"
    assert state["missing_slots"] == []
    assert state["task_card"]["known_facts"]["order_id"] == "A123456"


def test_build_context_keeps_clarifying_stage_when_slots_missing() -> None:
    request = ChatRequest(message="还是想查一下订单")

    state = build_context(
        {
            "request": request,
            "persisted_state": {
                "conversation_stage": "clarifying",
                "missing_slots": ["order_id"],
            },
        }
    )

    assert state["conversation_stage"] == "clarifying"
    assert state["missing_slots"] == ["order_id"]


def test_build_context_includes_account_user_id_from_request() -> None:
    request = ChatRequest(message="帮我查一下我账号下有哪些未签收的订单", user_id="user-123")

    state = build_context(
        {
            "request": request,
            "persisted_state": {},
        }
    )

    assert state["resolved_facts"]["account_user_id"] == "user-123"
    assert state["slots"]["account_user_id"]["source"] == "session"


def test_build_context_extracts_refund_and_after_sales_slots() -> None:
    request = ChatRequest(message="我要申请订单 A123456 的换货，退款单号 R20260625001 也查一下")

    state = build_context(
        {
            "request": request,
            "persisted_state": {},
        }
    )

    assert state["resolved_facts"]["order_id"] == "A123456"
    assert state["resolved_facts"]["refund_id"] == "R20260625001"
    assert state["resolved_facts"]["after_sales_type"] == "换货"
    assert state["slots"]["after_sales_type"]["value"] == "换货"


def test_build_context_extracts_after_sales_issue_description() -> None:
    request = ChatRequest(message="订单号 A123456 我要申请换货，屏幕碎了而且有明显划痕")

    state = build_context(
        {
            "request": request,
            "persisted_state": {},
        }
    )

    assert state["resolved_facts"]["order_id"] == "A123456"
    assert state["resolved_facts"]["after_sales_type"] == "换货"
    assert state["resolved_facts"]["issue_description"] == "屏幕碎了而且有明显划痕"


def test_build_context_does_not_treat_refund_id_as_order_id() -> None:
    request = ChatRequest(message="退款单号 R20260625001 到哪一步了")

    state = build_context(
        {
            "request": request,
            "persisted_state": {},
        }
    )

    assert state["resolved_facts"]["refund_id"] == "R20260625001"
    assert "order_id" not in state["resolved_facts"]


def test_build_context_extracts_after_sales_case_id_without_treating_it_as_order_id() -> None:
    request = ChatRequest(message="售后单号 AS20260626001 到哪一步了")

    state = build_context(
        {
            "request": request,
            "persisted_state": {},
        }
    )

    assert state["resolved_facts"]["after_sales_case_id"] == "AS20260626001"
    assert "order_id" not in state["resolved_facts"]


def test_build_context_drops_persisted_order_id_when_it_matches_refund_id() -> None:
    request = ChatRequest(message="我要投诉你们并要求赔偿")

    state = build_context(
        {
            "request": request,
            "persisted_state": {
                "resolved_facts": {
                    "order_id": "R20260625001",
                    "refund_id": "R20260625001",
                },
                "slots": {
                    "order_id": {"value": "R20260625001", "source": "history"},
                    "refund_id": {"value": "R20260625001", "source": "history"},
                },
            },
        }
    )

    assert state["resolved_facts"]["refund_id"] == "R20260625001"
    assert "order_id" not in state["resolved_facts"]
    assert "order_id" not in state["slots"]
