from app.services.agents.skill_router import assign_skill


def test_assign_skill_selects_after_sales_for_after_sales_scenario() -> None:
    state = assign_skill(
        {
            "scenario": "after_sales_apply",
            "category_hint": "after_sales",
        }
    )

    assert state["selected_skill"] == "after_sales"
    assert state["skill_metadata"]["domains"] == ["after_sales"]
    assert "after_sales_apply" in state["skill_metadata"]["scenarios"]


def test_assign_skill_uses_default_when_no_skill_matches() -> None:
    state = assign_skill(
        {
            "scenario": "campaign_qa",
            "category_hint": "campaign",
        }
    )

    assert state["selected_skill"] == "default"
    assert state["skill_metadata"]["domains"] == []


def test_assign_skill_selects_transaction_for_transaction_scenario() -> None:
    state = assign_skill(
        {
            "scenario": "order_tracking",
            "category_hint": "transaction",
        }
    )

    assert state["selected_skill"] == "transaction"
    assert state["skill_metadata"]["domains"] == ["transaction"]
    assert "order_tracking" in state["skill_metadata"]["scenarios"]
    assert state["skill_metadata"]["router_policy_domain"] == "transaction"
