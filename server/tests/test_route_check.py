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
