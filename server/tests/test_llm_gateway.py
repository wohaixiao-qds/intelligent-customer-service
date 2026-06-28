from app.services.llm import LLMMessage, LLMRequest
from app.services.llm.gateway import (
    BackendProfile,
    MisconfiguredLLMProviderError,
    ModelGateway,
    _build_json_response_format,
)


class BrokenProvider:
    provider_name = "broken"

    def generate(self, request: LLMRequest):
        raise MisconfiguredLLMProviderError("provider is not configured")


def test_model_gateway_uses_mock_provider_by_default() -> None:
    gateway = ModelGateway(
        backend_profiles={"mock": BackendProfile(name="mock", type="mock", model="mock")}
    )

    response = gateway.generate(
        LLMRequest(
            task="router",
            messages=[LLMMessage(role="user", content="帮我查一下订单到哪了")],
        )
    )

    assert response.provider == "mock"
    assert "[mock:router]" in response.output_text


def test_model_gateway_applies_model_route_overrides() -> None:
    gateway = ModelGateway(
        backend_profiles={"mock": BackendProfile(name="mock", type="mock", model="mock")}
    )

    response = gateway.generate(
        LLMRequest(
            task="response",
            messages=[LLMMessage(role="user", content="优惠券退款怎么算")],
        ),
        model_route={
            "provider": "mock",
            "model": "gpt-4.1",
            "max_output_tokens": 640,
        },
    )

    assert response.provider == "mock"
    assert response.model == "gpt-4.1"


def test_model_gateway_falls_back_to_mock_when_provider_is_misconfigured() -> None:
    gateway = ModelGateway(
        providers={
            "broken": BrokenProvider(),
            "mock": gateway_provider_mock(),
        },
        backend_profiles={
            "broken": BackendProfile(
                name="broken",
                type="openai_compatible",
                model="glm-4.5",
                api_key=None,
            ),
            "mock": BackendProfile(name="mock", type="mock", model="mock"),
        },
        default_provider="broken",
        fallback_provider="mock",
    )

    response = gateway.generate(
        LLMRequest(
            task="router",
            messages=[LLMMessage(role="user", content="我要投诉")],
        )
    )

    assert response.provider == "mock"
    assert response.raw["fallback_from"] == "broken"


def test_model_gateway_supports_multiple_backend_aliases() -> None:
    gateway = ModelGateway(
        backend_profiles={
            "qwen": BackendProfile(
                name="qwen",
                type="openai_compatible",
                model="qwen-plus",
                api_key="test",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            ),
            "mock": BackendProfile(name="mock", type="mock", model="mock"),
        },
        providers={
            "qwen": gateway_provider_alias("qwen"),
            "mock": gateway_provider_mock(),
        },
        default_provider="qwen",
        fallback_provider="mock",
    )

    response = gateway.generate(
        LLMRequest(
            task="router",
            messages=[LLMMessage(role="user", content="查一下退款进度")],
        )
    )

    assert response.provider == "qwen"


def test_build_json_response_format_uses_json_schema_for_lmstudio() -> None:
    response_format = _build_json_response_format(backend_name="lmstudio", task="router")

    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["name"] == "router_response"


def test_build_json_response_format_uses_json_object_for_default_openai_compatible() -> None:
    response_format = _build_json_response_format(backend_name="qwen", task="router")

    assert response_format == {"type": "json_object"}


def gateway_provider_mock():
    from app.services.llm.gateway import MockLLMProvider

    return MockLLMProvider()


def gateway_provider_alias(name: str):
    from app.services.llm.gateway import MockLLMProvider

    return MockLLMProvider(backend_name=name)
