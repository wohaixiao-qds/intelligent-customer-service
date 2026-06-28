from __future__ import annotations

import os

_DEFAULT_PROVIDER = os.getenv("MODEL_ROUTE_PROVIDER", "openai")
_ECONOMY_MODEL = os.getenv("MODEL_ROUTE_ECONOMY_MODEL", "gpt-4.1-mini")
_BALANCED_MODEL = os.getenv("MODEL_ROUTE_BALANCED_MODEL", "gpt-4.1")
_PREMIUM_MODEL = os.getenv("MODEL_ROUTE_PREMIUM_MODEL", "gpt-4.1-pro")

MODEL_ROUTE_POLICIES: dict[str, dict[str, object]] = {
    "economy": {
        "model": _ECONOMY_MODEL,
        "provider": _DEFAULT_PROVIDER,
        "cost_per_1k_tokens_usd": 0.0008,
        "max_output_tokens": 320,
    },
    "balanced": {
        "model": _BALANCED_MODEL,
        "provider": _DEFAULT_PROVIDER,
        "cost_per_1k_tokens_usd": 0.003,
        "max_output_tokens": 640,
    },
    "premium": {
        "model": _PREMIUM_MODEL,
        "provider": _DEFAULT_PROVIDER,
        "cost_per_1k_tokens_usd": 0.012,
        "max_output_tokens": 900,
    },
}

MODEL_COST_POLICY: dict[str, object] = {
    "default_budget_usd": 0.004,
    "high_risk_budget_usd": 0.012,
    "premium_scenarios": {"complaint_escalation"},
}
