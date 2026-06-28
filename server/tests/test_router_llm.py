from __future__ import annotations

from app.core import config as config_module
from app.schemas.chat import ChatRequest
from app.services.agents import llm_router as llm_router_module
from app.services.agents import router as router_module
from app.services.agents.router import route_query
from app.services.llm import LLMProviderError


class _FakeLLMResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class _FakeLLMGateway:
    def __init__(self, output_text: str | list[str]) -> None:
        if isinstance(output_text, list):
            self.output_texts = list(output_text)
        else:
            self.output_texts = [output_text]
        self.index = 0

    def generate(self, request):
        output_text = self.output_texts[min(self.index, len(self.output_texts) - 1)]
        self.index += 1
        return _FakeLLMResponse(output_text)


class _SequenceGatewayWithProviderError:
    def __init__(self, outputs: list[str | Exception]) -> None:
        self.outputs = outputs
        self.index = 0

    def generate(self, request):
        output = self.outputs[min(self.index, len(self.outputs) - 1)]
        self.index += 1
        if isinstance(output, Exception):
            raise output
        return _FakeLLMResponse(output)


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
    assert state["recovery_path"] == ["llm_primary"]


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
    assert state["recovery_path"] == ["rule_primary"]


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


def test_route_query_uses_after_sales_router_prompt_for_after_sales_domain(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured: list[str] = []

    def _fake_render_prompt(name: str, **kwargs):
        captured.append(name)
        return "prompt"

    monkeypatch.setattr(llm_router_module, "render_prompt", _fake_render_prompt)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.88,"reason":"LLM 命中售后申请"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="我想申请换货"),
            "normalized_query": "我想申请换货",
        }
    )

    assert captured == ["domain_router_llm", "after_sales_router_llm"]
    assert state["scenario"] == "after_sales_apply"
    assert state["category_hint"] == "after_sales"
    assert state["recovery_path"] == ["llm_primary"]


def test_route_query_uses_unknown_after_sales_baseline_before_llm_subrouting(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured_inputs: list[tuple[str, str | None]] = []

    def _fake_route_with_llm(state, *, intent, scenario, category_hint):  # noqa: ANN001
        captured_inputs.append((scenario, category_hint))
        return {
            "intent": "sop",
            "scenario": "sop_qa",
            "category_hint": "after_sales",
            "intent_confidence": 0.88,
            "decision_reason": "LLM 命中售后流程咨询",
            "route_source": "llm_primary",
            "recovery_action": None,
            "recovery_reason": None,
            "router_policy": {"domain": "after_sales"},
            "recovery_path": ["llm_primary"],
            "prompt_versions": {"domain_router_llm": "v1", "after_sales_router_llm": "v1"},
        }

    monkeypatch.setattr(router_module, "route_with_llm", _fake_route_with_llm)

    state = route_query(
        {
            "request": ChatRequest(message="怎么申请售后？"),
            "normalized_query": "怎么申请售后？",
        }
    )

    assert captured_inputs == [("unknown_qa", "after_sales")]
    assert state["scenario"] == "sop_qa"
    assert state["category_hint"] == "after_sales"


def test_route_query_falls_back_to_after_sales_rule_path_when_llm_payload_is_invalid(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                "not json",
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="售后一直卡在检测中怎么办？"),
            "normalized_query": "售后一直卡在检测中怎么办？",
        }
    )

    assert state["scenario"] == "after_sales_progress"
    assert state["category_hint"] == "after_sales"
    assert state["recovery_path"] == ["llm_primary", "retry_compact_prompt", "fallback_rule"]
    assert "LLM 路由恢复为规则兜底" in state["decision_reason"]


def test_route_query_retries_compact_prompt_for_after_sales_parse_error(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured_modes: list[str] = []

    def _fake_render_prompt(name: str, **kwargs):
        if name == "after_sales_router_llm":
            captured_modes.append(str(kwargs.get("compact_mode")))
        return "prompt"

    monkeypatch.setattr(llm_router_module, "render_prompt", _fake_render_prompt)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                "not json",
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.86,"reason":"compact retry 命中售后申请"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="订单 A123456 我要申请换货"),
            "normalized_query": "订单 A123456 我要申请换货",
        }
    )

    assert state["scenario"] == "after_sales_apply"
    assert state["recovery_path"] == ["llm_primary", "retry_compact_prompt"]
    assert "llm_parse_error" in state["decision_reason"]
    assert captured_modes == ["no", "yes"]


def test_route_query_retries_compact_prompt_for_after_sales_provider_error(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _SequenceGatewayWithProviderError(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                LLMProviderError("temporary timeout"),
                '{"intent":"sop","scenario":"after_sales_progress","category_hint":"after_sales","confidence":0.82,"reason":"compact retry 命中进度查询"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="售后单号 AS20260626001 到哪一步了"),
            "normalized_query": "售后单号 AS20260626001 到哪一步了",
        }
    )

    assert state["scenario"] == "after_sales_progress"
    assert state["recovery_path"] == ["llm_primary", "retry_compact_prompt"]
    assert "llm_provider_error" in state["decision_reason"]


def test_route_query_retries_compact_prompt_for_after_sales_invalid_output(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","reason":"缺少 confidence"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.84,"reason":"compact retry 命中售后申请"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="订单 A123456 我要申请换货"),
            "normalized_query": "订单 A123456 我要申请换货",
        }
    )

    assert state["scenario"] == "after_sales_apply"
    assert state["recovery_path"] == ["llm_primary", "retry_compact_prompt"]
    assert "invalid_output:missing_fields:confidence" in state["decision_reason"]


def test_route_query_marks_after_sales_multi_intent_from_llm(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.79,"is_multi_intent":true,"reason":"同时包含售后申请和投诉升级诉求"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="帮我申请售后，顺便我要投诉"),
            "normalized_query": "帮我申请售后，顺便我要投诉",
        }
    )

    assert state["scenario"] == "after_sales_apply"
    assert state["recovery_path"] == ["llm_primary", "clarify_ready"]
    assert state["route_status"] == "ambiguous"
    assert "多个并列诉求" in str(state["route_conflict_reason"])


def test_route_query_marks_after_sales_apply_and_process_combo_as_multi_intent(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.82,"is_multi_intent":true,"reason":"同时包含售后申请和流程咨询"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="我要换货，退货怎么寄回"),
            "normalized_query": "我要换货，退货怎么寄回",
        }
    )

    assert state["scenario"] == "unknown_qa"
    assert state["category_hint"] == "after_sales"
    assert state["recovery_path"] == ["llm_primary", "clarify_ready"]
    assert state["route_status"] == "ambiguous"
    assert "多个并列诉求" in str(state["route_conflict_reason"])


def test_route_query_clarifies_low_confidence_high_risk_after_sales_route(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"policy","scenario":"complaint_escalation","category_hint":"after_sales","confidence":0.70,"reason":"疑似投诉升级"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="我不认可你们的检测结果"),
            "normalized_query": "我不认可你们的检测结果",
        }
    )

    assert state["scenario"] == "complaint_escalation"
    assert state["recovery_path"] == ["llm_primary", "clarify_ready"]
    assert state["route_status"] == "ambiguous"
    assert "high_risk_low_confidence" in state["decision_reason"]


def test_route_query_uses_unknown_after_sales_baseline_for_dispute_when_llm_enabled(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured_inputs: list[tuple[str, str | None]] = []

    def _fake_route_with_llm(state, *, intent, scenario, category_hint):  # noqa: ANN001
        captured_inputs.append((scenario, category_hint))
        return {
            "intent": "policy",
            "scenario": "complaint_escalation",
            "category_hint": "after_sales",
            "intent_confidence": 0.83,
            "decision_reason": "LLM 将售后争议识别为投诉升级",
            "route_source": "llm_primary",
            "recovery_action": None,
            "recovery_reason": None,
            "router_policy": {"domain": "after_sales"},
            "recovery_path": ["llm_primary"],
            "prompt_versions": {"domain_router_llm": "v1", "after_sales_router_llm": "v1"},
        }

    monkeypatch.setattr(router_module, "route_with_llm", _fake_route_with_llm)

    state = route_query(
        {
            "request": ChatRequest(message="你们说不是质量问题我不认可"),
            "normalized_query": "你们说不是质量问题我不认可",
        }
    )

    assert captured_inputs == [("unknown_qa", "after_sales")]
    assert state["scenario"] == "complaint_escalation"
    assert state["category_hint"] == "after_sales"


def test_route_query_marks_after_sales_low_confidence_path(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.92,"reason":"LLM 命中售后域"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.51,"reason":"更像售后申请"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="这个订单的耳机我想申请售后处理"),
            "normalized_query": "这个订单的耳机我想申请售后处理",
        }
    )

    assert state["scenario"] == "after_sales_apply"
    assert state["category_hint"] == "after_sales"
    assert state["recovery_path"] == ["llm_primary", "clarify_ready"]
    assert "置信度较低" in state["decision_reason"]


def test_route_query_stops_after_domain_router_when_not_after_sales(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured: list[str] = []

    def _fake_render_prompt(name: str, **kwargs):
        captured.append(name)
        return "prompt"

    monkeypatch.setattr(llm_router_module, "render_prompt", _fake_render_prompt)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            '{"intent":"policy","scenario":"policy_qa","category_hint":"policy","confidence":0.91,"reason":"LLM 命中发票规则"}'
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="订单完成后还能补开发票吗？"),
            "normalized_query": "订单完成后还能补开发票吗？",
        }
    )

    assert captured == ["domain_router_llm"]
    assert state["scenario"] == "policy_qa"
    assert state["category_hint"] == "policy"


def test_llm_router_keeps_after_sales_domain_for_followup_priority_message(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured: list[str] = []

    def _fake_render_prompt(name: str, **kwargs):
        captured.append(name)
        return "prompt"

    monkeypatch.setattr(llm_router_module, "render_prompt", _fake_render_prompt)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"unknown","scenario":"unknown_qa","category_hint":"after_sales","confidence":0.91,"reason":"LLM 识别为售后优先级确认后的跟进"}',
                '{"intent":"sop","scenario":"after_sales_apply","category_hint":"after_sales","confidence":0.89,"reason":"LLM 确认优先处理售后申请"}',
            ]
        ),
    )

    state = route_query(
        {
            "request": ChatRequest(message="先处理售后申请"),
            "normalized_query": "先处理售后申请",
        }
    )

    assert captured == ["domain_router_llm", "after_sales_router_llm"]
    assert state["scenario"] == "after_sales_apply"
    assert state["category_hint"] == "after_sales"


def test_llm_router_supports_transaction_subrouter_interface(monkeypatch) -> None:
    monkeypatch.setattr(config_module.settings, "llm_router_enabled", True)
    captured: list[str] = []

    def _fake_render_prompt(name: str, **kwargs):
        captured.append(name)
        return "prompt"

    monkeypatch.setattr(llm_router_module, "render_prompt", _fake_render_prompt)
    monkeypatch.setattr(
        llm_router_module,
        "get_model_gateway",
        lambda: _FakeLLMGateway(
            [
                '{"intent":"transaction","scenario":"order_tracking","category_hint":"transaction","confidence":0.93,"reason":"LLM 命中交易域"}',
                '{"intent":"transaction","scenario":"order_tracking","category_hint":"transaction","confidence":0.91,"reason":"LLM 命中物流查询"}',
            ]
        ),
    )

    llm_route = llm_router_module.route_with_llm(
        {
            "request": ChatRequest(message="我的订单到哪了"),
            "normalized_query": "我的订单到哪了",
        },
        intent="transaction",
        scenario="order_tracking",
        category_hint="transaction",
    )

    assert captured == ["domain_router_llm", "transaction_router_llm"]
    assert llm_route is not None
    assert llm_route["scenario"] == "order_tracking"
    assert llm_route["category_hint"] == "transaction"
    assert llm_route["router_policy"]["domain"] == "transaction"


def test_llm_router_resolves_transaction_policy_from_shared_router_policy() -> None:
    llm_route = llm_router_module._resolve_route_policy(  # type: ignore[attr-defined]
        scenario="order_tracking",
        category_hint="transaction",
    )

    assert llm_route["domain"] == "transaction"
    assert llm_route["allowed_scenarios"] == [
        "order_tracking",
        "account_order_list_lookup",
        "refund_progress",
    ]
    assert llm_route["recovery_actions"]["parse_error"] == "fallback_rule"
