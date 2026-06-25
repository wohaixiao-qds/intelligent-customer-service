from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import replace
from functools import lru_cache
from typing import Protocol

from openai import OpenAI

from app.core.config import settings
from app.services.llm.schemas import LLMMessage, LLMRequest, LLMResponse


class LLMProviderError(RuntimeError):
    pass


class UnsupportedLLMProviderError(LLMProviderError):
    pass


class MisconfiguredLLMProviderError(LLMProviderError):
    pass


class LLMProvider(Protocol):
    provider_name: str

    def generate(self, request: LLMRequest) -> LLMResponse: ...


@dataclass(slots=True)
class BackendProfile:
    name: str
    type: str
    model: str
    api_key: str | None = None
    base_url: str | None = None
    organization: str | None = None
    project: str | None = None


class MockLLMProvider:
    provider_name = "mock"

    def __init__(self, backend_name: str = "mock") -> None:
        self._backend_name = backend_name

    def generate(self, request: LLMRequest) -> LLMResponse:
        user_message = _last_user_message(request.messages)
        if request.response_format == "json":
            output_text = '{"mode":"mock","task":"%s"}' % request.task
        else:
            output_text = f"[mock:{request.task}] {user_message or 'no_input'}"
        return LLMResponse(
            provider=self._backend_name,
            model=request.model or settings.llm_default_model,
            output_text=output_text,
            finish_reason="mock_completed",
            usage={"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            raw={"mock": True, "task": request.task, "backend_type": "mock"},
        )


class OpenAIProvider:
    provider_name = "openai_compatible"

    def __init__(self, profile: BackendProfile) -> None:
        self._profile = profile
        self._client: OpenAI | None = None

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self._profile.api_key:
            raise MisconfiguredLLMProviderError(
                f"LLM backend `{self._profile.name}` is missing api_key."
            )

        response = self._get_client().responses.create(
            model=request.model or self._profile.model or settings.llm_default_model,
            input=[
                {
                    "role": message.role,
                    "content": [{"type": "input_text", "text": message.content}],
                }
                for message in request.messages
            ],
            max_output_tokens=request.max_output_tokens,
            temperature=request.temperature,
            metadata=request.metadata or None,
        )
        return LLMResponse(
            provider=self._profile.name,
            model=str(getattr(response, "model", request.model or self._profile.model)),
            output_text=_extract_output_text(response),
            finish_reason=str(getattr(response, "status", "completed")),
            usage=_extract_usage(response),
            raw={
                "id": getattr(response, "id", None),
                "backend_type": self._profile.type,
            },
        )

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(
                api_key=self._profile.api_key,
                base_url=self._profile.base_url or None,
                organization=self._profile.organization or None,
                project=self._profile.project or None,
                timeout=settings.llm_timeout_seconds,
            )
        return self._client


class ModelGateway:
    def __init__(
        self,
        *,
        providers: dict[str, LLMProvider] | None = None,
        default_provider: str | None = None,
        fallback_provider: str | None = None,
        backend_profiles: dict[str, BackendProfile] | None = None,
    ) -> None:
        self._backend_profiles = backend_profiles or load_backend_profiles()
        self._providers = providers or self._build_providers(self._backend_profiles)
        self._default_provider = default_provider or settings.llm_default_backend
        self._fallback_provider = fallback_provider or settings.llm_fallback_backend

    def generate(
        self,
        request: LLMRequest,
        *,
        model_route: dict[str, object] | None = None,
    ) -> LLMResponse:
        resolved_request = self._resolve_request(request, model_route=model_route)
        provider = self._providers.get(resolved_request.provider or "")
        if provider is None:
            raise UnsupportedLLMProviderError(
                f"Unsupported LLM backend: {resolved_request.provider}"
            )

        try:
            return provider.generate(resolved_request)
        except MisconfiguredLLMProviderError as error:
            fallback = self._resolve_fallback_provider(resolved_request.provider)
            if fallback is None:
                raise error
            fallback_request = replace(resolved_request, provider=fallback)
            fallback_response = self._providers[fallback].generate(fallback_request)
            fallback_response.raw["fallback_from"] = resolved_request.provider
            fallback_response.raw["fallback_reason"] = str(error)
            return fallback_response

    def _resolve_request(
        self,
        request: LLMRequest,
        *,
        model_route: dict[str, object] | None,
    ) -> LLMRequest:
        route = model_route or {}
        provider = (
            request.provider
            or _read_string(route.get("provider"))
            or _read_string(route.get("backend"))
            or self._default_provider
        )
        profile = self._backend_profiles.get(provider or "")
        default_model = profile.model if profile is not None else settings.llm_default_model
        model = request.model or _read_string(route.get("model")) or default_model
        max_output_tokens = request.max_output_tokens or _read_int(route.get("max_output_tokens"))
        return replace(
            request,
            provider=provider,
            model=model,
            max_output_tokens=max_output_tokens,
        )

    def _resolve_fallback_provider(self, active_provider: str | None) -> str | None:
        if not self._fallback_provider:
            return None
        if self._fallback_provider == active_provider:
            return None
        if self._fallback_provider not in self._providers:
            return None
        return self._fallback_provider

    def _build_providers(
        self,
        backend_profiles: dict[str, BackendProfile],
    ) -> dict[str, LLMProvider]:
        providers: dict[str, LLMProvider] = {}
        for backend_name, profile in backend_profiles.items():
            if profile.type == "mock":
                providers[backend_name] = MockLLMProvider(backend_name=backend_name)
                continue
            if profile.type == "openai_compatible":
                providers[backend_name] = OpenAIProvider(profile)
                continue
            raise UnsupportedLLMProviderError(
                f"Unsupported LLM backend type `{profile.type}` for backend `{backend_name}`."
            )
        return providers


@lru_cache(maxsize=1)
def get_model_gateway() -> ModelGateway:
    return ModelGateway()


def load_backend_profiles() -> dict[str, BackendProfile]:
    profiles = _load_profiles_from_json(settings.llm_backend_profiles_json)
    if profiles:
        return profiles

    if settings.llm_api_key or settings.llm_base_url:
        return {
            settings.llm_default_backend: BackendProfile(
                name=settings.llm_default_backend,
                type="openai_compatible",
                model=settings.llm_default_model,
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url,
                organization=settings.llm_organization,
                project=settings.llm_project,
            ),
            "mock": BackendProfile(name="mock", type="mock", model="mock"),
        }

    if settings.openai_api_key or settings.openai_base_url:
        return {
            settings.llm_default_backend: BackendProfile(
                name=settings.llm_default_backend,
                type="openai_compatible",
                model=settings.llm_default_model,
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url,
                organization=settings.openai_organization,
                project=settings.openai_project,
            ),
            "mock": BackendProfile(name="mock", type="mock", model="mock"),
        }

    return {
        "mock": BackendProfile(name="mock", type="mock", model="mock"),
    }


def _extract_output_text(response: object) -> str:
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    output = getattr(response, "output", None)
    if not isinstance(output, list):
        return ""

    texts: list[str] = []
    for item in output:
        content = getattr(item, "content", None)
        if not isinstance(content, list):
            continue
        for part in content:
            text = getattr(part, "text", None)
            if isinstance(text, str) and text.strip():
                texts.append(text.strip())
    return "\n".join(texts)


def _extract_usage(response: object) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return {}

    return {
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
        "total_tokens": int(getattr(usage, "total_tokens", 0) or 0),
    }


def _last_user_message(messages: list[LLMMessage]) -> str:
    for message in reversed(messages):
        if message.role == "user":
            return message.content
    return messages[-1].content if messages else ""


def _read_string(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _read_int(value: object) -> int | None:
    return value if isinstance(value, int) and value > 0 else None


def _load_profiles_from_json(value: str | None) -> dict[str, BackendProfile]:
    if not value:
        return {}

    raw = json.loads(value)
    if not isinstance(raw, dict):
        raise MisconfiguredLLMProviderError("LLM_BACKEND_PROFILES_JSON must be a JSON object.")

    profiles: dict[str, BackendProfile] = {}
    for backend_name, item in raw.items():
        if not isinstance(item, dict):
            raise MisconfiguredLLMProviderError(
                f"Backend profile `{backend_name}` must be a JSON object."
            )
        profiles[backend_name] = BackendProfile(
            name=backend_name,
            type=str(item.get("type") or "openai_compatible"),
            model=str(item.get("model") or settings.llm_default_model),
            api_key=_read_string(item.get("api_key")),
            base_url=_read_string(item.get("base_url")),
            organization=_read_string(item.get("organization")),
            project=_read_string(item.get("project")),
        )

    if "mock" not in profiles:
        profiles["mock"] = BackendProfile(name="mock", type="mock", model="mock")
    return profiles
