from __future__ import annotations

import pytest

from app.core.config import settings
from app.services.llm.gateway import get_model_gateway


@pytest.fixture(autouse=True)
def isolate_test_environment(monkeypatch: pytest.MonkeyPatch):
    for env_name in (
        "ALL_PROXY",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "all_proxy",
        "http_proxy",
        "https_proxy",
    ):
        monkeypatch.delenv(env_name, raising=False)

    monkeypatch.setattr(settings, "llm_default_backend", "mock")
    monkeypatch.setattr(settings, "llm_fallback_backend", "mock")
    monkeypatch.setattr(settings, "llm_router_enabled", False)
    monkeypatch.setattr(settings, "llm_response_enabled", False)
    # Agent LLM layers default OFF for tests (deterministic, independent of the
    # production .env). Tests that exercise a layer patch it ON explicitly.
    monkeypatch.setattr(settings, "agent_understand_llm_enabled", False)
    monkeypatch.setattr(settings, "agent_synthesize_llm_enabled", False)
    monkeypatch.setattr(settings, "agent_tool_planner_llm_enabled", False)
    monkeypatch.setattr(settings, "llm_api_key", None)
    monkeypatch.setattr(settings, "llm_base_url", None)
    monkeypatch.setattr(settings, "openai_api_key", None)
    monkeypatch.setattr(settings, "openai_base_url", None)
    monkeypatch.setattr(settings, "llm_backend_profiles_json", None)

    get_model_gateway.cache_clear()
    yield
    get_model_gateway.cache_clear()
