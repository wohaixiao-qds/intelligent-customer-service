from app.schemas.chat import ChatRequest
from app.services.agents.route_check import check_route


def test_route_check_marks_topic_mismatch_as_inconsistent() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
            "scenario": "campaign_qa",
            "persisted_state": {"scenario": "campaign_qa"},
        }
    )

    assert state["route_status"] == "inconsistent"
    assert state["should_reset_context"] is True
    assert state["route_signals"]["detected_topics"] == ["order"]


def test_route_check_accepts_account_scope_order_lookup_when_route_is_correct() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
            "scenario": "account_order_list_lookup",
        }
    )

    assert state["route_status"] == "valid"
    assert state["route_signals"]["unsupported_capability"] is None


def test_route_check_allows_campaign_and_refund_combo_for_coupon_refund_question() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="优惠券用了以后退款金额怎么算？"),
            "normalized_query": "优惠券用了以后退款金额怎么算？",
            "scenario": "campaign_qa",
        }
    )

    assert state["route_status"] == "valid"


def test_route_check_marks_parallel_requests_as_ambiguous() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="优惠券退款怎么算，顺便帮我查下订单到哪了"),
            "normalized_query": "优惠券退款怎么算，顺便帮我查下订单到哪了",
            "scenario": "campaign_qa",
        }
    )

    assert state["route_status"] == "ambiguous"
    assert state["route_signals"]["multi_intent"] is True


def test_route_check_allows_product_and_after_sales_mix_for_warranty_question() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="蓝牙耳机进水了 能修吗"),
            "normalized_query": "蓝牙耳机进水了 能修吗",
            "scenario": "product_qa",
        }
    )

    assert state["route_status"] == "valid"
    assert state["route_signals"]["detected_topics"] == ["after_sales", "product"]


def test_route_check_allows_policy_product_and_after_sales_mix_for_warranty_question() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="耳机进水了还能保修吗"),
            "normalized_query": "耳机进水了还能保修吗",
            "scenario": "policy_qa",
        }
    )

    assert state["route_status"] == "valid"
    assert set(state["route_signals"]["detected_topics"]) == {"after_sales", "policy", "product"}


def test_route_check_allows_after_sales_and_policy_mix_for_shipping_rule_question() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="退货运费谁承担"),
            "normalized_query": "退货运费谁承担",
            "scenario": "sop_qa",
        }
    )

    assert state["route_status"] == "valid"
    assert set(state["route_signals"]["detected_topics"]) == {"after_sales", "policy"}


def test_route_check_allows_policy_product_and_after_sales_mix_for_return_eligibility() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="这个商品还能退货吗？"),
            "normalized_query": "这个商品还能退货吗？",
            "scenario": "policy_qa",
        }
    )

    assert state["route_status"] == "valid"
    assert set(state["route_signals"]["detected_topics"]) == {"after_sales", "policy", "product"}


def test_route_check_allows_after_sales_apply_with_order_id_context() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="订单 A123456 我要换货"),
            "normalized_query": "订单 A123456 我要换货",
            "scenario": "after_sales_apply",
            "resolved_facts": {
                "order_id": "A123456",
                "after_sales_type": "换货",
            },
        }
    )

    assert state["route_status"] == "valid"
    assert set(state["route_signals"]["detected_topics"]) == {"after_sales", "order"}


def test_route_check_allows_after_sales_progress_with_case_lookup() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="售后单号 AS20260626001 到哪一步了？"),
            "normalized_query": "售后单号 AS20260626001 到哪一步了？",
            "scenario": "after_sales_progress",
            "resolved_facts": {"after_sales_case_id": "AS20260626001"},
        }
    )

    assert state["route_status"] == "valid"
    assert "after_sales" in state["route_signals"]["detected_topics"]


def test_route_check_preserves_upstream_ambiguous_status_and_reason() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="我要申请退货，另外我要投诉检测结果"),
            "normalized_query": "我要申请退货，另外我要投诉检测结果",
            "scenario": "after_sales_apply",
            "route_status": "ambiguous",
            "route_conflict_reason": "LLM 检测到多个并列诉求，建议拆开处理或先确认优先级。",
            "route_signals": {"multi_intent": True},
        }
    )

    assert state["route_status"] == "ambiguous"
    assert state["route_conflict_reason"] == "LLM 检测到多个并列诉求，建议拆开处理或先确认优先级。"
    assert state["route_signals"]["multi_intent"] is True
    assert "after_sales" in state["route_signals"]["detected_topics"]


def test_route_check_preserves_upstream_inconsistent_status_when_reason_missing() -> None:
    state = check_route(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "normalized_query": "帮我查一下我账号下有哪些未签收的订单",
            "scenario": "campaign_qa",
            "route_status": "inconsistent",
            "persisted_state": {"scenario": "campaign_qa"},
        }
    )

    assert state["route_status"] == "inconsistent"
    assert state["should_reset_context"] is True
    assert "不一致" in str(state["route_conflict_reason"])
    assert state["route_signals"]["detected_topics"] == ["order"]
