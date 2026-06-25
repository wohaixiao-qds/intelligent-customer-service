from app.schemas.chat import ChatRequest
from app.services.agents.model_router import select_model_route


def test_model_router_uses_economy_tier_for_clarify() -> None:
    route = select_model_route(
        {
            "request": ChatRequest(message="请补充订单号"),
            "next_action": "clarify",
            "scenario": "order_tracking",
            "recent_messages": [],
            "retrieval_hits": [],
        }
    )

    assert route["tier"] == "economy"
    assert route["budget_action"] == "allow"


def test_model_router_downgrades_premium_when_budget_is_exceeded() -> None:
    route = select_model_route(
        {
            "request": ChatRequest(message="投诉" * 5000),
            "next_action": "handoff",
            "scenario": "unknown_qa",
            "recent_messages": [],
            "retrieval_hits": [],
        }
    )

    assert route["requested_tier"] == "premium"
    assert route["tier"] in {"balanced", "economy"}
    assert route["budget_action"] in {"downgraded", "budget_exceeded"}
