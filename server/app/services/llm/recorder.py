"""LLM call recorder — harness-first observability layer.

Records every :class:`ModelGateway` call when a recorder is active, so the
runtime can attach the full LLM trace to :class:`WorkflowRunResult` and the
harness can measure latency / call-count / token cost alongside quality.

Design rules:
- Zero behaviour change. When no recorder is active (the default outside a
  ``with llm_call_recorder()`` block), the gateway is completely untouched
  and incurs no overhead.
- One record per *public* gateway call (fallbacks inside the gateway are
  captured as metadata on the same record, not separate records).
- Cassette replay is intentionally deferred to Phase 1; this module only
  writes cassettes when ``settings.llm_cassette_dir`` is configured.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Any, Iterator
from uuid import UUID

from app.core.config import settings

if TYPE_CHECKING:
    from app.services.llm.schemas import LLMRequest, LLMResponse


@dataclass(slots=True)
class LLMCallRecord:
    task: str
    provider: str | None
    model: str | None
    response_format: str
    message_count: int
    input_chars: int
    output_text: str
    output_chars: int
    finish_reason: str
    usage: dict[str, int]
    latency_ms: int
    fallback_from: str | None
    error: str | None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_active_recorder: ContextVar[list[LLMCallRecord] | None] = ContextVar(
    "llm_call_recorder", default=None
)


def get_active_recorder() -> list[LLMCallRecord] | None:
    """Return the active recorder list, or ``None`` when instrumentation is off."""
    return _active_recorder.get()


@contextmanager
def llm_call_recorder() -> Iterator[list[LLMCallRecord]]:
    """Activate a fresh recorder for the duration of the ``with`` block."""
    records: list[LLMCallRecord] = []
    token = _active_recorder.set(records)
    try:
        yield records
    finally:
        _active_recorder.reset(token)


@contextmanager
def recorder_armed(records: list[LLMCallRecord]) -> Iterator[None]:
    """Bind ``records`` as the active recorder for a single, non-yielding span.

    Use this to instrument streaming generators (e.g. the SSE agent runtime)
    where a ``with llm_call_recorder()`` block would span the generator's own
    ``yield`` statements. FastAPI drives such generators via a threadpool, and
    each ``next()`` runs in a fresh ``contextvars.Context`` copy — so a token
    created by ``set()`` in one iteration cannot be ``reset()`` in another
    (``ValueError: ... was created in a different Context``).

    Bracketing each ``next()`` pull with this helper keeps ``set``/``reset``
    inside one context (no ``yield`` between them), which both avoids the
    cross-context ``ValueError`` and ensures LLM calls made during that pull
    are recorded against the shared ``records`` list.
    """
    token = _active_recorder.set(records)
    try:
        yield
    finally:
        _active_recorder.reset(token)


def summarize_call(
    request: LLMRequest,
    response: LLMResponse | None,
    *,
    latency_ms: int,
    error: str | None,
) -> LLMCallRecord:
    """Build a record from a request/response pair (response ``None`` on error)."""
    message_count = len(request.messages)
    input_chars = sum(len(message.content) for message in request.messages)
    if response is None:
        return LLMCallRecord(
            task=request.task,
            provider=request.provider,
            model=request.model,
            response_format=request.response_format,
            message_count=message_count,
            input_chars=input_chars,
            output_text="",
            output_chars=0,
            finish_reason="error",
            usage={},
            latency_ms=latency_ms,
            fallback_from=None,
            error=error,
            metadata=dict(request.metadata),
        )
    raw = response.raw if isinstance(response.raw, dict) else {}
    return LLMCallRecord(
        task=request.task,
        provider=response.provider,
        model=response.model,
        response_format=request.response_format,
        message_count=message_count,
        input_chars=input_chars,
        output_text=response.output_text,
        output_chars=len(response.output_text),
        finish_reason=response.finish_reason,
        usage=dict(response.usage or {}),
        latency_ms=latency_ms,
        fallback_from=raw.get("fallback_from"),
        error=None,
        metadata=dict(request.metadata),
    )


def record_call(record: LLMCallRecord) -> None:
    """Append a record iff a recorder is active; otherwise no-op."""
    records = _active_recorder.get()
    if records is not None:
        records.append(record)


def summarize_stream_call(
    request: LLMRequest,
    *,
    output_text: str,
    provider: str | None,
    model: str | None,
    latency_ms: int,
    error: str | None,
) -> LLMCallRecord:
    """Build a record for a streamed call (aggregated text, no LLMResponse)."""
    message_count = len(request.messages)
    input_chars = sum(len(message.content) for message in request.messages)
    return LLMCallRecord(
        task=request.task,
        provider=provider,
        model=model,
        response_format=request.response_format,
        message_count=message_count,
        input_chars=input_chars,
        output_text=output_text,
        output_chars=len(output_text),
        finish_reason="error" if error else "streamed",
        usage={},
        latency_ms=latency_ms,
        fallback_from=None,
        error=error,
        metadata=dict(request.metadata),
    )


def measure() -> "_LatencyTimer":
    return _LatencyTimer()


class _LatencyTimer:
    """Tiny perf_counter wrapper so call sites stay readable."""

    __slots__ = ("_started",)

    def __init__(self) -> None:
        self._started = perf_counter()

    def elapsed_ms(self) -> int:
        return int((perf_counter() - self._started) * 1000)


def write_cassette(
    records: list[LLMCallRecord],
    *,
    session_id: UUID | str | None,
    turn_index: int,
) -> Path | None:
    """Persist captured records to the cassette dir when configured.

    Returns the written path, or ``None`` when cassettes are disabled or empty.
    """
    cassette_dir = settings.llm_cassette_dir
    if not cassette_dir or not records:
        return None

    target_dir = Path(cassette_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    key = str(session_id) if session_id is not None else "nosession"
    path = target_dir / f"cassette-{key}-turn{turn_index:03d}.json"
    payload = {
        "session_id": key,
        "turn_index": turn_index,
        "call_count": len(records),
        "calls": [record.to_dict() for record in records],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
