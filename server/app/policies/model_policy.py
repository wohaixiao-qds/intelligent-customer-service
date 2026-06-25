from __future__ import annotations

MODEL_ROUTE_POLICIES: dict[str, dict[str, object]] = {
    "economy": {
        "model": "gpt-4.1-mini",
        "provider": "openai",
        "cost_per_1k_tokens_usd": 0.0008,
        "max_output_tokens": 320,
    },
    "balanced": {
        "model": "gpt-4.1",
        "provider": "openai",
        "cost_per_1k_tokens_usd": 0.003,
        "max_output_tokens": 640,
    },
    "premium": {
        "model": "gpt-4.1-pro",
        "provider": "openai",
        "cost_per_1k_tokens_usd": 0.012,
        "max_output_tokens": 900,
    },
}

MODEL_COST_POLICY: dict[str, object] = {
    "default_budget_usd": 0.004,
    "high_risk_budget_usd": 0.012,
    "premium_scenarios": {"complaint_escalation"},
}
