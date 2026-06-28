from app.schemas.chat import ChatRequest
from app.services.agents.decision import make_decision


def test_decision_uses_tool_for_order_tracking_with_order_id() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="查一下订单 A123456 到哪了"),
            "scenario": "order_tracking",
            "resolved_facts": {"order_id": "A123456"},
        }
    )

    assert state["next_action"] == "tool"
    assert state["response_mode"] == "tool"


def test_decision_clarifies_order_tracking_without_slots() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我看下订单到哪了"),
            "scenario": "order_tracking",
            "resolved_facts": {},
        }
    )

    assert state["next_action"] == "clarify"
    assert "order_id" in state["missing_slots"]


def test_decision_clarifies_when_route_is_inconsistent() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "scenario": "campaign_qa",
            "route_status": "inconsistent",
            "route_conflict_reason": "当前问题命中 order 主题，但当前路由落在 campaign_qa。",
        }
    )

    assert state["next_action"] == "clarify"
    assert state["clarify_reason_code"] == "route_inconsistent"


def test_decision_uses_tool_for_account_order_list_lookup_with_account_context() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查一下我账号下有哪些未签收的订单"),
            "scenario": "account_order_list_lookup",
            "route_status": "valid",
            "resolved_facts": {"account_user_id": "user-1"},
        }
    )

    assert state["next_action"] == "tool"
    assert state["response_mode"] == "tool"


def test_decision_falls_back_to_handoff_on_tool_timeout() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查下订单 A123456 到哪了"),
            "scenario": "order_tracking",
            "resolved_facts": {"order_id": "A123456"},
            "tool_status": "tool_timeout",
            "tool_results": [
                {
                    "tool_name": "query_logistics",
                    "status": "timeout",
                    "data": {},
                    "error_code": "tool_timeout",
                    "error_message": "timeout",
                    "fallback_action": "handoff",
                }
            ],
        }
    )

    assert state["next_action"] == "handoff"
    assert state["response_mode"] == "direct_response"
    assert "超时" in state["decision_reason"]


def test_decision_uses_tool_fallback_action_for_after_sales_timeout() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查下售后单 AS20260626001 到哪一步了"),
            "scenario": "after_sales_progress",
            "resolved_facts": {"after_sales_case_id": "AS20260626001"},
            "tool_status": "tool_timeout",
            "tool_results": [
                {
                    "tool_name": "query_after_sales_case",
                    "status": "timeout",
                    "data": {},
                    "error_code": "tool_timeout",
                    "error_message": "timeout",
                    "fallback_action": "handoff",
                }
            ],
        }
    )

    assert state["next_action"] == "handoff"
    assert state["response_mode"] == "direct_response"
    assert "售后工具调用超时" in state["decision_reason"]


def test_decision_uses_tool_fallback_action_for_after_sales_failure() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查下售后单 AS20260626001 到哪一步了"),
            "scenario": "after_sales_progress",
            "resolved_facts": {"after_sales_case_id": "AS20260626001"},
            "tool_status": "tool_failed",
            "tool_results": [
                {
                    "tool_name": "query_after_sales_case",
                    "status": "failed",
                    "data": {},
                    "error_code": "tool_runtime_error",
                    "error_message": "downstream unavailable",
                    "fallback_action": "clarify",
                }
            ],
        }
    )

    assert state["next_action"] == "clarify"
    assert state["response_mode"] == "direct_response"
    assert "售后工具调用失败" in state["decision_reason"]


def test_decision_clarifies_unknown_scenario_instead_of_defaulting_to_retrieval() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="这个情况怎么算"),
            "scenario": "unknown_qa",
            "resolved_facts": {},
        }
    )

    assert state["next_action"] == "clarify"
    assert state["response_mode"] == "direct_response"
    assert "优先澄清" in state["decision_reason"]


def test_decision_clarifies_action_request_even_when_policy_qa_is_detected() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我开个发票"),
            "normalized_query": "帮我开个发票",
            "intent": "policy",
            "scenario": "policy_qa",
            "route_status": "valid",
            "route_signals": {"detected_topics": ["policy"]},
        }
    )

    assert state["next_action"] == "clarify"
    assert state["response_mode"] == "direct_response"
    assert state["clarify_reason_code"] == "answerability_guard"
    assert "执行或处理请求" in state["decision_reason"]


def test_decision_keeps_retrieval_for_policy_question_with_clear_question_cue() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="订单完成后还能补开发票吗？"),
            "normalized_query": "订单完成后还能补开发票吗？",
            "intent": "policy",
            "scenario": "policy_qa",
            "route_status": "valid",
            "route_signals": {"detected_topics": ["policy"]},
        }
    )

    assert state["next_action"] == "reply"
    assert state["response_mode"] == "retrieval"
    assert "执行或处理请求" not in state["decision_reason"]


def test_decision_keeps_retrieval_for_after_sales_process_question_with_question_cue() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="怎么申请售后？"),
            "normalized_query": "怎么申请售后？",
            "intent": "sop",
            "scenario": "sop_qa",
            "route_status": "valid",
            "route_signals": {"detected_topics": ["after_sales"]},
        }
    )

    assert state["next_action"] == "reply"
    assert state["response_mode"] == "retrieval"


def test_decision_clarifies_after_sales_apply_without_required_slots() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我申请售后"),
            "normalized_query": "帮我申请售后",
            "intent": "sop",
            "scenario": "after_sales_apply",
            "route_status": "valid",
            "resolved_facts": {},
        }
    )

    assert state["next_action"] == "clarify"
    assert "order_id" in state["missing_slots"]
    assert "after_sales_type" in state["missing_slots"]
    assert "issue_description" in state["missing_slots"]


def test_decision_clarifies_after_sales_apply_with_only_order_id() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="订单号 A123456，帮我申请售后"),
            "normalized_query": "订单号 A123456，帮我申请售后",
            "scenario": "after_sales_apply",
            "route_status": "valid",
            "resolved_facts": {"order_id": "A123456"},
        }
    )

    assert state["next_action"] == "clarify"
    assert state["missing_slots"] == ["after_sales_type", "issue_description"]


def test_decision_clarifies_after_sales_apply_with_only_after_sales_type() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="我要申请换货"),
            "normalized_query": "我要申请换货",
            "scenario": "after_sales_apply",
            "route_status": "valid",
            "resolved_facts": {"after_sales_type": "换货"},
        }
    )

    assert state["next_action"] == "clarify"
    assert state["missing_slots"] == ["order_id", "issue_description"]


def test_decision_clarifies_after_sales_apply_with_order_and_type_but_without_issue() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="订单号 A123456 我要申请换货"),
            "normalized_query": "订单号 A123456 我要申请换货",
            "scenario": "after_sales_apply",
            "route_status": "valid",
            "resolved_facts": {"order_id": "A123456", "after_sales_type": "换货"},
        }
    )

    assert state["next_action"] == "clarify"
    assert state["missing_slots"] == ["issue_description"]


def test_decision_replies_with_capability_boundary_after_sales_apply_slots_ready() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="订单号 A123456 我要申请换货，屏幕碎了而且有明显划痕"),
            "normalized_query": "订单号 A123456 我要申请换货，屏幕碎了而且有明显划痕",
            "scenario": "after_sales_apply",
            "route_status": "valid",
            "resolved_facts": {
                "order_id": "A123456",
                "after_sales_type": "换货",
                "issue_description": "屏幕碎了而且有明显划痕",
            },
        }
    )

    assert state["next_action"] == "reply"
    assert state["response_mode"] == "direct_response"
    assert state["clarify_reason_code"] == "after_sales_apply_intake_ready"


def test_decision_uses_tool_for_after_sales_progress_with_case_id() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="售后单号 AS20260626001 到哪一步了"),
            "normalized_query": "售后单号 AS20260626001 到哪一步了",
            "scenario": "after_sales_progress",
            "route_status": "valid",
            "resolved_facts": {"after_sales_case_id": "AS20260626001"},
        }
    )

    assert state["next_action"] == "tool"
    assert state["response_mode"] == "tool"


def test_decision_clarifies_after_sales_progress_without_lookup_key() -> None:
    state = make_decision(
        {
            "request": ChatRequest(message="帮我查下售后进度"),
            "normalized_query": "帮我查下售后进度",
            "scenario": "after_sales_progress",
            "route_status": "valid",
            "resolved_facts": {},
        }
    )

    assert state["next_action"] == "clarify"
    assert "after_sales_case_id" in state["missing_slots"]
