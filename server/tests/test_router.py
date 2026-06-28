from app.schemas.chat import ChatRequest
from app.services.agents.router import route_query


def test_route_query_detects_campaign_intent() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="优惠券用了以后退款怎么算"),
            "normalized_query": "优惠券用了以后退款怎么算",
        }
    )

    assert state["intent"] == "campaign"
    assert state["category_hint"] == "campaign"
    assert state["scenario"] == "campaign_qa"


def test_route_query_marks_order_tracking_scenario_for_unknown_query() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="查看一下我的订单走哪里了"),
            "normalized_query": "查看一下我的订单走哪里了",
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "order_tracking"


def test_route_query_marks_unsigned_order_question_as_account_order_lookup() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "account_order_list_lookup"


def test_route_query_marks_plain_account_order_list_question_as_account_order_lookup() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="我现在有哪些订单"),
            "normalized_query": "我现在有哪些订单",
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "account_order_list_lookup"
    assert "交易服务请求" in state["decision_reason"]
    assert "列表型表达" in state["decision_reason"]


def test_route_query_keeps_invoice_question_on_policy_path() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="订单完成后还能补开发票吗？"),
            "normalized_query": "订单完成后还能补开发票吗？",
        }
    )

    assert state["intent"] == "policy"
    assert state["category_hint"] == "policy"
    assert state["scenario"] == "policy_qa"


def test_route_query_does_not_misclassify_single_order_tracking_as_account_order_lookup() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="我的订单到哪了"),
            "normalized_query": "我的订单到哪了",
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "order_tracking"
    assert "轨迹查询表达" in state["decision_reason"]


def test_route_query_inherits_previous_scenario_for_slot_only_followup() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="订单号 A123456"),
            "normalized_query": "订单号 A123456",
            "conversation_stage": "clarifying",
            "persisted_state": {
                "intent": "transaction",
                "scenario": "order_tracking",
                "missing_slots": ["order_id"],
            },
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "order_tracking"
    assert "沿用" in state["decision_reason"]


def test_route_query_does_not_inherit_previous_campaign_for_new_order_question() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
            "conversation_stage": "resolving",
            "persisted_state": {
                "intent": "campaign",
                "scenario": "campaign_qa",
            },
        }
    )

    assert state["scenario"] == "account_order_list_lookup"
    assert "沿用" not in state["decision_reason"]


def test_route_query_prioritizes_refund_progress_when_refund_id_is_present() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="退款单号 R20260625001 到哪一步了"),
            "normalized_query": "退款单号 R20260625001 到哪一步了",
            "resolved_facts": {"refund_id": "R20260625001"},
        }
    )

    assert state["intent"] == "transaction"
    assert state["scenario"] == "refund_progress"


def test_route_query_prioritizes_complaint_over_refund_context() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="我要投诉你们并要求赔偿"),
            "normalized_query": "我要投诉你们并要求赔偿",
            "conversation_stage": "resolving",
            "persisted_state": {
                "intent": "policy",
                "scenario": "refund_progress",
            },
            "resolved_facts": {"refund_id": "R20260625001"},
        }
    )

    assert state["scenario"] == "complaint_escalation"
    assert "高风险诉求" in state["decision_reason"]


def test_route_query_routes_after_sales_process_question_to_after_sales_knowledge() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="怎么申请售后？"),
            "normalized_query": "怎么申请售后？",
        }
    )

    assert state["scenario"] == "sop_qa"
    assert state["category_hint"] == "after_sales"
    assert "售后流程咨询" in state["decision_reason"]


def test_route_query_routes_after_sales_rule_question_to_after_sales_knowledge() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="耳机进水了还能保修吗？"),
            "normalized_query": "耳机进水了还能保修吗？",
        }
    )

    assert state["scenario"] == "policy_qa"
    assert state["category_hint"] == "after_sales"
    assert "售后规则咨询" in state["decision_reason"]


def test_route_query_prioritizes_after_sales_apply_for_repair_request() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="我要申请维修"),
            "normalized_query": "我要申请维修",
        }
    )

    assert state["scenario"] == "after_sales_apply"
    assert state["category_hint"] == "after_sales"


def test_route_query_prioritizes_after_sales_progress_for_case_lookup() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="售后单号 AS20260626001 到哪一步了？"),
            "normalized_query": "售后单号 AS20260626001 到哪一步了？",
            "resolved_facts": {"after_sales_case_id": "AS20260626001"},
        }
    )

    assert state["scenario"] == "after_sales_progress"
    assert state["category_hint"] == "after_sales"


def test_route_query_prioritizes_after_sales_progress_for_stuck_detection_status() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="售后一直卡在检测中怎么办？"),
            "normalized_query": "售后一直卡在检测中怎么办？",
        }
    )

    assert state["scenario"] == "after_sales_progress"
    assert state["category_hint"] == "after_sales"


def test_route_query_prioritizes_complaint_for_after_sales_dispute_when_llm_disabled() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="你们说不是质量问题我不认可"),
            "normalized_query": "你们说不是质量问题我不认可",
        }
    )

    assert state["scenario"] == "complaint_escalation"


def test_route_query_keeps_return_shipping_question_on_process_path() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="退货怎么寄回去？"),
            "normalized_query": "退货怎么寄回去？",
        }
    )

    assert state["scenario"] == "sop_qa"
    assert state["category_hint"] == "after_sales"


def test_route_query_routes_after_sales_material_requirement_to_policy_qa() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="申请售后需要准备什么材料？"),
            "normalized_query": "申请售后需要准备什么材料？",
        }
    )

    assert state["scenario"] == "policy_qa"
    assert state["category_hint"] == "after_sales"


def test_route_query_routes_return_shipping_fee_question_to_sop_qa() -> None:
    state = route_query(
        {
            "request": ChatRequest(message="退货运费谁承担？"),
            "normalized_query": "退货运费谁承担？",
        }
    )

    assert state["scenario"] == "sop_qa"
    assert state["category_hint"] == "after_sales"
