from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

LLMRole = Literal["system", "user", "assistant"]
LLMResponseFormat = Literal["text", "json"]


@dataclass(slots=True)
class LLMMessage:
    role: LLMRole
    content: str


@dataclass(slots=True)
class LLMRequest:
    task: str
    messages: list[LLMMessage]
    provider: str | None = None
    model: str | None = None
    temperature: float = 0.0
    top_p: float | None = None
    repetition_penalty: float | None = None
    max_output_tokens: int | None = None
    response_format: LLMResponseFormat = "text"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LLMResponse:
    provider: str
    model: str
    output_text: str
    finish_reason: str
    usage: dict[str, int] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
