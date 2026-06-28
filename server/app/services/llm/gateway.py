from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import replace
from functools import lru_cache
from typing import Protocol

from openai import OpenAI

from app.core.config import settings
from app.services.llm import recorder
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

    def generate_stream(self, request: LLMRequest):  # noqa: ANN201
        # Mock has no real tokenizer; emit the full text as a single chunk so
        # streaming consumers still get one delta + completion.
        yield self.generate(request).output_text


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

        max_tokens = request.max_output_tokens
        if self._profile.base_url and "/api/coding/" in self._profile.base_url:
            max_tokens = max(max_tokens or 0, 256)

        kwargs: dict[str, object] = {
            "model": request.model or self._profile.model or settings.llm_default_model,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in request.messages
            ],
            "max_tokens": max_tokens,
            "temperature": request.temperature,
        }
        if request.top_p is not None:
            kwargs["top_p"] = request.top_p
        # repetition_penalty is not a standard OpenAI parameter; the OpenAI SDK
        # rejects unknown top-level kwargs, so route it through extra_body (LM
        # Studio / vLLM read it from the request body).
        extra_body: dict[str, object] = {}
        if request.repetition_penalty is not None:
            extra_body["repetition_penalty"] = request.repetition_penalty
        if extra_body:
            kwargs["extra_body"] = extra_body
        if request.response_format == "json":
            kwargs["response_format"] = _build_json_response_format(
                backend_name=self._profile.name,
                task=request.task,
            )

        response = self._get_client().chat.completions.create(**kwargs)
        return LLMResponse(
            provider=self._profile.name,
            model=str(getattr(response, "model", request.model or self._profile.model)),
            output_text=_extract_chat_completion_text(response),
            finish_reason=_extract_finish_reason(response),
            usage=_extract_chat_completion_usage(response),
            raw={
                "id": getattr(response, "id", None),
                "backend_type": self._profile.type,
            },
        )

    def generate_stream(self, request: LLMRequest):  # noqa: ANN201
        """Yield output text deltas via chat.completions stream=True.

        Only used for free-text generation (synthesize). On any failure the
        caller falls back to the non-streaming path, so we let exceptions
        propagate.
        """
        if not self._profile.api_key:
            raise MisconfiguredLLMProviderError(
                f"LLM backend `{self._profile.name}` is missing api_key."
            )
        kwargs: dict[str, object] = {
            "model": request.model or self._profile.model or settings.llm_default_model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "max_tokens": request.max_output_tokens,
            "temperature": request.temperature,
            "stream": True,
        }
        if request.top_p is not None:
            kwargs["top_p"] = request.top_p
        extra_body: dict[str, object] = {}
        if request.repetition_penalty is not None:
            extra_body["repetition_penalty"] = request.repetition_penalty
        if extra_body:
            kwargs["extra_body"] = extra_body
        stream = self._get_client().chat.completions.create(**kwargs)
        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0].delta, "content", None)
            if delta:
                yield delta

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
        self._default_provider = _select_provider_name(
            default_provider or settings.llm_default_backend,
            available=self._providers,
            allow_none=False,
        )
        self._fallback_provider = _select_provider_name(
            fallback_provider or settings.llm_fallback_backend,
            available=self._providers,
            allow_none=True,
        )

    def generate(
        self,
        request: LLMRequest,
        *,
        model_route: dict[str, object] | None = None,
    ) -> LLMResponse:
        # Harness-first instrumentation: record only when a recorder is active.
        # With no active recorder this is a zero-overhead passthrough.
        if recorder.get_active_recorder() is None:
            return self._generate_impl(request, model_route=model_route)

        timer = recorder.measure()
        try:
            response = self._generate_impl(request, model_route=model_route)
        except Exception as exc:  # noqa: BLE001 — record then re-raise unchanged
            recorder.record_call(
                recorder.summarize_call(
                    request,
                    None,
                    latency_ms=timer.elapsed_ms(),
                    error=repr(exc),
                )
            )
            raise
        recorder.record_call(
            recorder.summarize_call(
                request,
                response,
                latency_ms=timer.elapsed_ms(),
                error=None,
            )
        )
        return response

    def generate_stream(
        self,
        request: LLMRequest,
        *,
        model_route: dict[str, object] | None = None,
    ):  # noqa: ANN201
        """Yield output text deltas. Falls back to a single full-text chunk if
        the resolved provider has no ``generate_stream`` or on configuration
        error, so callers always get at least one delta."""
        resolved_request = self._resolve_request(request, model_route=model_route)
        provider = self._providers.get(resolved_request.provider or "")
        if provider is None:
            raise UnsupportedLLMProviderError(
                f"Unsupported LLM backend: {resolved_request.provider}"
            )
        stream_fn = getattr(provider, "generate_stream", None)
        if stream_fn is None:
            yield provider.generate(resolved_request).output_text
            return
        try:
            yield from self._recorded_stream(stream_fn, resolved_request, provider)
        except MisconfiguredLLMProviderError:
            fallback = self._resolve_fallback_provider(resolved_request.provider)
            if fallback is None:
                raise
            yield self._providers[fallback].generate(
                replace(resolved_request, provider=fallback)
            ).output_text

    def _recorded_stream(self, stream_fn, request, provider):  # noqa: ANN001, ANN202
        """Wrap a provider stream so one aggregated LLMCallRecord is captured."""
        if recorder.get_active_recorder() is None:
            yield from stream_fn(request)
            return
        timer = recorder.measure()
        chunks: list[str] = []
        try:
            for chunk in stream_fn(request):
                chunks.append(chunk)
                yield chunk
        except Exception as exc:  # noqa: BLE001
            recorder.record_call(
                recorder.summarize_stream_call(
                    request,
                    output_text="".join(chunks),
                    provider=getattr(provider, "provider_name", request.provider),
                    model=request.model,
                    latency_ms=timer.elapsed_ms(),
                    error=repr(exc),
                )
            )
            raise
        recorder.record_call(
            recorder.summarize_stream_call(
                request,
                output_text="".join(chunks),
                provider=getattr(provider, "provider_name", request.provider),
                model=request.model,
                latency_ms=timer.elapsed_ms(),
                error=None,
            )
        )

    def _generate_impl(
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


def _extract_chat_completion_text(response: object) -> str:
    choices = getattr(response, "choices", None)
    if not isinstance(choices, list):
        return ""
    texts: list[str] = []
    for choice in choices:
        message = getattr(choice, "message", None)
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            texts.append(content.strip())
    return "\n".join(texts)


def _build_json_response_format(*, backend_name: str, task: str) -> dict[str, object]:
    # LM Studio 当前不接受 json_object，但支持 json_schema。
    if backend_name == "lmstudio":
        schema = _json_schema_for_task(task)
        return {
            "type": "json_schema",
            "json_schema": {
                "name": f"{task}_response",
                "schema": schema,
            },
        }

    # 默认 OpenAI-compatible 路径仍使用 json_object。
    return {"type": "json_object"}


_UNDERSTAND_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": True,
    "properties": {
        "dialog_act": {
            "type": "string",
            "enum": ["execute", "clarify", "recall", "identity", "boundary", "chitchat"],
        },
        "intent": {"type": "string"},
        "emotion": {
            "type": "string",
            "enum": ["calm", "frustrated", "angry", "urgent"],
        },
        "urgency": {"type": "number"},
        "facts": {"type": "object"},
        "ready_to_execute": {"type": "boolean"},
        "one_question": {"type": "string"},
        "continue_strength": {
            "type": "string",
            "enum": ["hard", "soft", "none"],
        },
        "confidence": {"type": "number"},
        "reason": {"type": "string"},
    },
    "required": ["dialog_act", "intent", "confidence", "reason"],
}

_ROUTER_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": True,
    "properties": {
        "intent": {"type": "string"},
        "scenario": {"type": "string"},
        "category_hint": {"type": "string"},
        "confidence": {"type": "number"},
        "reason": {"type": "string"},
        "is_multi_intent": {"type": "boolean"},
    },
}

_JUDGE_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": True,
    "properties": {
        "naturalness": {"type": "number"},
        "empathy": {"type": "number"},
        "relevance": {"type": "number"},
        "resolution": {"type": "number"},
        "groundedness": {"type": "number"},
        "reason": {"type": "string"},
    },
    "required": [
        "naturalness",
        "empathy",
        "relevance",
        "resolution",
        "groundedness",
        "reason",
    ],
}


_TOOL_PLANNER_JSON_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": True,
    "properties": {
        "tool_name": {"type": "string"},
        "argument_keys": {"type": "array", "items": {"type": "string"}},
        "reason": {"type": "string"},
    },
    "required": ["reason"],
}


def _json_schema_for_task(task: str) -> dict[str, object]:
    if task == "understand":
        return _UNDERSTAND_JSON_SCHEMA
    if task == "judge":
        return _JUDGE_JSON_SCHEMA
    if task == "tool_planner":
        return _TOOL_PLANNER_JSON_SCHEMA
    return _ROUTER_JSON_SCHEMA


def _select_provider_name(
    candidate: str | None,
    *,
    available: dict[str, LLMProvider],
    allow_none: bool,
) -> str | None:
    if candidate and candidate in available:
        return candidate
    if "mock" in available:
        return "mock"
    if available:
        return next(iter(available))
    if allow_none:
        return None
    return candidate


def _extract_finish_reason(response: object) -> str:
    choices = getattr(response, "choices", None)
    if not isinstance(choices, list) or not choices:
        return "completed"
    finish_reason = getattr(choices[0], "finish_reason", None)
    return str(finish_reason or "completed")


def _extract_chat_completion_usage(response: object) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    if usage is None:
        return {}

    return {
        "input_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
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
