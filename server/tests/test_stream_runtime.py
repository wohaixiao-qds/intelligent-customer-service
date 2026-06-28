"""Phase 2b — streaming runtime + gateway streaming tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.core.config import settings
from app.schemas.chat import ChatContext, ChatRequest
from app.services.agents.runtime import stream_agent_runtime
from app.services.llm import LLMMessage, LLMRequest, ModelGateway
from app.services.llm.gateway import MockLLMProvider


def _request(message: str = "你是机器人吗") -> ChatRequest:
    return ChatRequest(session_id=uuid4(), message=message, context=ChatContext())


def test_stream_yields_events_in_order_flag_off() -> None:
    """flag off: node events → answer_start → one answer_delta (draft) → done."""
    events = list(
        stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
    )
    types = [e["type"] for e in events]
    assert types[0] == "node"
    assert "answer_start" in types
    assert "answer_delta" in types
    assert types[-1] == "done"
    # node events all come before answer_start
    assert types.index("answer_start") > types.index("node")
    # done carries a WorkflowRunResult
    result = events[-1]["result"]
    assert result.response.action in {"reply", "clarify", "handoff"}


def test_stream_node_events_cover_pre_synthesize_chain() -> None:
    events = list(
        stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
    )
    node_names = [e["name"] for e in events if e["type"] == "node"]
    assert node_names[0] == "context"
    assert node_names[-1] == "response"
    # synthesize/guardrail must NOT run inside the graph (streamed separately)
    assert "synthesize" not in node_names
    assert "guardrail" not in node_names


def test_stream_real_token_deltas_when_synthesize_on() -> None:
    """flag on: answer arrives as multiple token deltas from generate_stream."""
    chunks = ["您", "好", "～", "在的"]

    def _fake_stream(request, *, model_route=None):  # noqa: ANN001
        yield from chunks

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.runtime.get_model_gateway"
    ) as gw:
        gw.return_value.generate_stream = _fake_stream
        gw.return_value.generate = lambda *a, **k: SimpleNamespace(
            output_text="".join(chunks)
        )
        events = list(
            stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
        )

    deltas = [e["text"] for e in events if e["type"] == "answer_delta"]
    assert deltas == chunks
    result = events[-1]["result"]
    assert result.response.answer == "您好～在的"


def test_stream_falls_back_to_draft_when_synthesize_fails() -> None:
    def _raising_stream(request, *, model_route=None):  # noqa: ANN001
        raise OSError("backend down")
        yield  # pragma: no cover - generator marker

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.runtime.get_model_gateway"
    ) as gw:
        gw.return_value.generate_stream = _raising_stream
        gw.return_value.generate = lambda *a, **k: SimpleNamespace(output_text="")
        events = list(
            stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
        )

    deltas = [e["text"] for e in events if e["type"] == "answer_delta"]
    assert deltas  # got the draft as a fallback delta
    assert events[-1]["result"].response.answer


def test_stream_mid_failure_replaces_partial_with_draft() -> None:
    """MAJOR-2 regression: partial tokens already pushed must be replaced by
    the draft, not concatenated or kept truncated."""
    def _partial_then_fail(request, *, model_route=None):  # noqa: ANN001
        yield "您"
        yield "好"
        raise OSError("mid-stream drop")

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.runtime.get_model_gateway"
    ) as gw:
        gw.return_value.generate_stream = _partial_then_fail
        gw.return_value.generate = lambda *a, **k: SimpleNamespace(output_text="")
        events = list(
            stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
        )

    types = [e["type"] for e in events]
    assert types.count("answer_delta") == 2  # the 2 partial tokens pushed
    assert "answer_replace" in types
    replace_text = next(e["text"] for e in events if e["type"] == "answer_replace")
    result = events[-1]["result"]
    assert result.response.answer == replace_text  # final = draft (replace text)


def test_stream_guardrail_override_emits_replace() -> None:
    """MAJOR-1 regression: when guardrail rewrites the answer, the client is
    told to replace its buffer with the guardrail version."""
    guardrail_reply = "您的情况我帮您升级转接人工客服处理。"

    def _fake_guardrail(state):  # noqa: ANN001
        return {"answer": guardrail_reply, "action": "handoff"}

    def _fake_stream(request, *, model_route=None):  # noqa: ANN001
        yield from ["原", "本", "的", "回", "复"]

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.runtime.get_model_gateway"
    ) as gw, patch("app.services.agents.runtime.apply_guardrail", _fake_guardrail):
        gw.return_value.generate_stream = _fake_stream
        gw.return_value.generate = lambda *a, **k: SimpleNamespace(output_text="")
        events = list(
            stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
        )

    deltas = [e["text"] for e in events if e["type"] == "answer_delta"]
    assert "".join(deltas) == "原本的回复"
    replace = [e for e in events if e["type"] == "answer_replace"]
    assert replace and replace[-1]["text"] == guardrail_reply
    assert events[-1]["result"].response.answer == guardrail_reply
    assert events[-1]["result"].response.action == "handoff"


def test_stream_no_replace_when_flag_off() -> None:
    """No spurious answer_replace on the flag-off draft path."""
    events = list(
        stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
    )
    assert not any(e["type"] == "answer_replace" for e in events)


def test_stream_grounding_revert_emits_replace() -> None:
    """MINOR-5: when grounding reverts, the streaming client gets
    answer_replace with the reverted text (stream/sync symmetry)."""
    reverted = "退款金额 100 元（回退草稿）。"

    def _fake_grounding(state):  # noqa: ANN001
        return {"answer": reverted, "confidence": 0.4, "risk_tags": ["possible_hallucination"]}

    chunks = ["这", "笔", "能", "退", "500", " 元"]

    def _fake_stream(request, *, model_route=None):  # noqa: ANN001
        yield from chunks

    with patch.object(settings, "agent_synthesize_llm_enabled", True), patch(
        "app.services.agents.runtime.get_model_gateway"
    ) as gw, patch(
        "app.services.agents.runtime.apply_grounding", _fake_grounding
    ):
        gw.return_value.generate_stream = _fake_stream
        gw.return_value.generate = lambda *a, **k: SimpleNamespace(output_text="")
        events = list(
            stream_agent_runtime(db=None, tenant_id=uuid4(), request=_request())
        )

    # streamed deltas carried 500, then grounding reverted.
    assert any("500" in e.get("text", "") for e in events if e["type"] == "answer_delta")
    replaces = [e for e in events if e["type"] == "answer_replace"]
    assert replaces, "grounding revert must emit answer_replace"
    assert replaces[-1]["text"] == reverted
    assert events[-1]["result"].response.answer == reverted
    assert "500" not in events[-1]["result"].response.answer


def test_gateway_generate_stream_openai_passthrough_no_recorder() -> None:
    """generate_stream without a recorder is a passthrough to the provider."""
    provider = MockLLMProvider(backend_name="mock")
    gw = ModelGateway(
        providers={"mock": provider},
        default_provider="mock",
        fallback_provider=None,
        backend_profiles={},
    )
    chunks = list(
        gw.generate_stream(
            LLMRequest(
                task="synthesize",
                messages=[LLMMessage(role="user", content="hi")],
            )
        )
    )
    assert len(chunks) == 1
    assert "[mock:synthesize]" in chunks[0]


def test_gateway_generate_stream_records_aggregated_call() -> None:
    from app.services.llm import get_active_recorder, llm_call_recorder

    provider = MockLLMProvider(backend_name="mock")
    gw = ModelGateway(
        providers={"mock": provider},
        default_provider="mock",
        fallback_provider=None,
        backend_profiles={},
    )
    with llm_call_recorder() as records:
        assert get_active_recorder() is records
        chunks = list(
            gw.generate_stream(
                LLMRequest(
                    task="synthesize",
                    messages=[LLMMessage(role="user", content="hi")],
                )
            )
        )
    assert len(records) == 1
    assert records[0].task == "synthesize"
    assert records[0].finish_reason == "streamed"
    assert records[0].output_text == chunks[0]
