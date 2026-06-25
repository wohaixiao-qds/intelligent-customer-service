from app.services.query_rewrite import rewrite_query


def test_rewrite_query_normalizes_ascii_and_detects_campaign() -> None:
    result = rewrite_query("  优惠券  退款   怎么算  ")

    assert result.normalized_query == "优惠券 退款 怎么算"
    assert result.intent == "campaign"
    assert result.category_hint == "campaign"


def test_rewrite_query_detects_unknown_intent_but_tracking_scenario() -> None:
    result = rewrite_query("查看一下我的订单走哪里了")

    assert result.normalized_query == "查看一下我的订单走哪里了"
    assert result.intent == "transaction"
    assert result.category_hint is None
    assert result.scenario == "order_tracking"


def test_rewrite_query_detects_account_order_list_scenario_for_plain_order_list_question() -> None:
    result = rewrite_query("我现在有哪些订单")

    assert result.intent == "transaction"
    assert result.category_hint is None
    assert result.scenario == "account_order_list_lookup"


def test_rewrite_query_marks_refund_progress_as_transaction_intent() -> None:
    result = rewrite_query("退款单号 R20260625001 到哪一步了")

    assert result.intent == "transaction"
    assert result.category_hint is None
    assert result.scenario == "refund_progress"


def test_rewrite_query_prefers_campaign_for_points_refund_question() -> None:
    result = rewrite_query("部分退款后积分会退回来吗？")

    assert result.intent == "campaign"
    assert result.category_hint == "campaign"
    assert result.scenario == "campaign_qa"


def test_rewrite_query_keeps_invoice_question_out_of_order_tracking() -> None:
    result = rewrite_query("订单完成后还能补开发票吗？")

    assert result.intent == "policy"
    assert result.category_hint == "policy"
    assert result.scenario == "policy_qa"
