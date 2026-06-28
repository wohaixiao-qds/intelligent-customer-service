from __future__ import annotations

from app.services.skills.base import SkillDefinition

TRANSACTION_SKILL = SkillDefinition(
    name="transaction",
    domains=("transaction",),
    scenarios=(
        "order_tracking",
        "account_order_list_lookup",
        "refund_progress",
    ),
    prompt_names=(
        "domain_router_llm",
        "transaction_router_llm",
        "router_llm",
    ),
    tool_names=(
        "query_account_orders",
        "query_logistics",
        "query_refund",
        "query_order",
    ),
    metadata={
        "description": "交易域 skill，承接订单列表、物流查询与退款进度场景。",
        "sub_scenarios": [
            "account_order_list_lookup",
            "order_tracking",
            "refund_progress",
        ],
        "guardrail": {
            "risk_tags": [],
            "high_risk_scenarios": [],
        },
        "response_prompts": {},
        "router_policy_domain": "transaction",
    },
)
