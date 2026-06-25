from app.services.agents.tool_planner import plan_tools


def test_tool_planner_builds_logistics_call_from_policy() -> None:
    state = plan_tools(
        {
            "scenario": "order_tracking",
            "resolved_facts": {
                "order_id": "A123456",
                "tracking_no": "SF1234567890",
            },
        }
    )

    assert state["tool_status"] == "planned"
    assert state["tool_calls"][0]["tool_name"] == "query_logistics"
    assert state["tool_calls"][0]["arguments"]["tracking_no"] == "SF1234567890"


def test_tool_planner_builds_account_order_lookup_call() -> None:
    state = plan_tools(
        {
            "scenario": "account_order_list_lookup",
            "resolved_facts": {
                "account_user_id": "user-123",
            },
        }
    )

    assert state["tool_status"] == "planned"
    assert state["tool_calls"][0]["tool_name"] == "query_account_orders"
    assert state["tool_calls"][0]["arguments"]["account_user_id"] == "user-123"
