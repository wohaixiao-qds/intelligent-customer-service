from __future__ import annotations

from app.core import config as config_module
from app.schemas.chat import ChatRequest
from app.services.agents import llm_router as llm_router_module
from app.services.agents import router as router_module
from app.services.agents.router import route_query


class _FakeLLMResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class _FakeLLMGateway:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text

    def generate(self, request):
        return _FakeLLMResponse(self.output_text)


def test_route_query_uses_llm_router_when_enabled(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            '{"intent":"policy","scenario":"policy_qa","category_hint":"policy","confidence":0.91,"reason":"LLM 命中退货规则"}'
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="订单完成后还能补开发票吗？"),
            "normalized_query": "订单完成后还能补开发票吗？",
        }
    )

    assert state["intent"] == "policy"
    assert state["scenario"] == "policy_qa"
    assert state["category_hint"] == "policy"
    assert state["intent_confidence"] == 0.91
    assert "LLM 命中退货规则" in state["decision_reason"]


def test_route_query_falls_back_to_rules_when_llm_payload_is_invalid(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(llm_router_module, "get_model_gateway", lambda: _FakeLLMGateway("not json"))

    state = route_query(
        {
            "request": ChatRequest(message="我现在有哪些订单"),
            "normalized_query": "我现在有哪些订单",
        }
    )

    assert state["scenario"] == "account_order_list_lookup"
    assert "列表型表达" in state["decision_reason"]


def test_route_query_keeps_default_behavior_when_llm_disabled(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", False)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            '{"intent":"policy","scenario":"policy_qa","category_hint":"policy","confidence":0.91,"reason":"should not be used"}'
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="我现在有哪些订单"),
            "normalized_query": "我现在有哪些订单",
        }
    )

    assert state["scenario"] == "account_order_list_lookup"
    assert "should not be used" not in state["decision_reason"]
