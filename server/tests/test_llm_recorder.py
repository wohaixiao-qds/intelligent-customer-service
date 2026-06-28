"""Phase 0.1 — LLM call recorder transparency & capture tests.

These prove the recorder is observably transparent (no active recorder ⇒
identical gateway behaviour) and that, when active, it captures every call
with latency / token / fallback metadata for the harness.
"""

from __future__ import annotations

from app.services.llm import (
    LLMMessage,
    LLMRequest,
    ModelGateway,
    get_active_recorder,
    llm_call_recorder,
)
from app.services.llm.gateway import MockLLMProvider


def _gateway() -> ModelGateway:
    return ModelGateway(
        providers={"mock": MockLLMProvider(backend_name="mock")},
        default_provider="mock",
        fallback_provider=None,
        backend_profiles={},
    )


def _request(task: str = "response") -> LLMRequest:
    return LLMRequest(
        task=task,
        messages=[LLMMessage(role="user", content="订单号 A12345")],
        response_format="text",
    )


def test_passthrough_when_no_recorder_active() -> None:
    """Without an active recorder the gateway behaves exactly as before."""
    assert get_active_recorder() is None
    response = _gateway().generate(_request())
    assert response.output_text.startswith("[mock:response]")
    assert get_active_recorder() is None


def test_records_call_when_recorder_active() -> None:
    gateway = _gateway()
    with llm_call_recorder() as records:
        assert get_active_recorder() is records
        gateway.generate(_request(task="understand"))

    assert len(records) == 1
    record = records[0]
    assert record.task == "understand"
    assert record.error is None
    assert record.latency_ms >= 0
    assert record.message_count == 1
    assert record.input_chars == len("订单号 A12345")
    assert record.output_text.startswith("[mock:understand]")
    assert record.finish_reason == "mock_completed"
    # recorder resets after the block
    assert get_active_recorder() is None


def test_records_multiple_calls_in_order() -> None:
    gateway = _gateway()
    with llm_call_recorder() as records:
        gateway.generate(_request(task="understand"))
        gateway.generate(_request(task="synthesize"))

    assert [r.task for r in records] == ["understand", "synthesize"]


def test_recorders_do_not_leak_across_contexts() -> None:
    """A recorder must only capture calls inside its own context."""
    gateway = _gateway()
    with llm_call_recorder() as first:
        gateway.generate(_request(task="a"))
        with llm_call_recorder() as nested:
            gateway.generate(_request(task="b"))
        assert [r.task for r in nested] == ["b"]
        gateway.generate(_request(task="c"))
    assert [r.task for r in first] == ["a", "c"]
