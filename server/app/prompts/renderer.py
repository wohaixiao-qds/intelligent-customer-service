from __future__ import annotations

from contextvars import ContextVar

from app.prompts.registry import get_prompt_registry

_PROMPT_TRACE: ContextVar[dict[str, str] | None] = ContextVar("prompt_trace", default=None)


class _PromptValues(dict[str, object]):
    def __missing__(self, key: str) -> object:
        raise KeyError(f"Missing prompt variable: {key}")


def render_prompt(
    name: str,
    *,
    version: str | None = None,
    selector: str | None = None,
    **values: object,
) -> str:
    template = get_prompt_registry().get(name=name, version=version, selector=selector)
    current_trace = dict(_PROMPT_TRACE.get() or {})
    current_trace[name] = template.version
    _PROMPT_TRACE.set(current_trace)
    return template.body.format_map(_PromptValues(values))


def reset_prompt_trace() -> None:
    _PROMPT_TRACE.set({})


def get_prompt_trace() -> dict[str, str]:
    return dict(_PROMPT_TRACE.get() or {})
