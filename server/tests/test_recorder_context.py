"""Regression: LLM recorder must survive cross-context streaming.

FastAPI drives SSE sync generators (``StreamingResponse``) via a threadpool,
so each ``next()`` on the generator runs inside a fresh
``contextvars.Context`` copy. A single ``with llm_call_recorder()`` block that
spans the generator's own ``yield`` statements sets the ContextVar in one
context copy and resets it (via the saved token) in another, raising
``ValueError: <Token ...> was created in a different Context``.

That exception used to be swallowed by ``chat_service.stream_chat`` and
surfaced to the frontend as a one-line ``"runtime failure"`` error on every
message. These tests pin both halves of the fix:

* the spanning-``with`` pattern is still fundamentally unsafe across context
  switches (documents the bug), and
* the per-step ``recorder_armed`` pattern drives cleanly and keeps recording.
"""

from __future__ import annotations

import contextvars

import pytest

from app.services.llm.recorder import (
    get_active_recorder,
    llm_call_recorder,
    recorder_armed,
)


def _drive_across_contexts(gen):
    """Drive ``gen`` one ``next()`` per fresh context copy.

    This mimics Starlette's threadpool iteration without standing up the full
    FastAPI/anyio stack: each step runs in an independent ``Context`` that
    inherits the recorder's default (``None``), exactly as a worker thread
    would.
    """
    while True:
        ctx = contextvars.copy_context()
        try:
            ctx.run(next, gen)
        except StopIteration:
            return


def test_spanning_recorder_raises_across_context_switches():
    """The OLD pattern: one ``with`` block spanning the generator's yields."""

    def gen():
        with llm_call_recorder() as records:
            records.append("a")
            yield
            records.append("b")
            yield  # ``with`` exits on the next resume, in a different context

    with pytest.raises(ValueError, match="different Context"):
        _drive_across_contexts(gen())


def test_recorder_armed_per_step_survives_context_switches():
    """The NEW pattern: re-arm around each non-yielding unit of work."""
    captured_lengths: list[int] = []

    def gen():
        records: list[str] = []
        for _ in range(3):
            with recorder_armed(records):
                # The recorder is bound in *this* step's context copy, so an
                # LLM call made here records against the shared list.
                assert get_active_recorder() is records
                captured_lengths.append(len(records))
                records.append("x")
            yield  # yield is outside the armed span — no token crosses it

    _drive_across_contexts(gen())  # must not raise

    # Recording still works across the context switches: each step sees the
    # list grow by one.
    assert captured_lengths == [0, 1, 2]


def test_recorder_unarmed_outside_span():
    """Outside an armed span (and outside any ``with``) there is no recorder."""

    def gen():
        records: list[str] = []
        with recorder_armed(records):
            assert get_active_recorder() is records
        yield
        # Resumed in a fresh context copy with no recorder active.
        assert get_active_recorder() is None

    _drive_across_contexts(gen())
