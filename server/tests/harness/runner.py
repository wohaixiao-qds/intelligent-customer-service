from __future__ import annotations

import json
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from json import dumps
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.core.config import settings
from app.prompts import get_prompt_registry, reset_prompt_trace, set_prompt_registry
from app.prompts.registry import PromptRegistry
from app.schemas.chat import ChatContext, ChatContextMessage, ChatRequest
from app.schemas.retrieval import RetrievalHit
from app.services.agent_workflow import WorkflowRunResult, run_chat_workflow
from app.services.agents.topic_signals import detect_hit_topics, detect_query_topics
from tests.harness.schema import (
    HarnessReplayCase,
    HarnessScenarioCase,
    HarnessToolResultSpec,
    replay_dir,
    scenario_dir,
)

_MOCK_EMBED_TOPICS = (
    "order",
    "refund",
    "campaign",
    "after_sales",
    "complaint",
    "policy",
    "product",
)
_HARNESS_PROMPT_NAMESPACE = uuid5(NAMESPACE_URL, "intelligent-customer-service/harness-prompts")


def load_scenarios(path: Path | None = None) -> list[HarnessScenarioCase]:
    base_dir = path or scenario_dir()
    scenarios: list[HarnessScenarioCase] = []
    for file_path in sorted(base_dir.glob("*.json")):
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        scenarios.append(HarnessScenarioCase.model_validate(payload))
    return scenarios


def load_history_replays(path: Path | None = None) -> list[HarnessReplayCase]:
    base_dir = path or replay_dir()
    replays: list[HarnessReplayCase] = []
    for file_path in sorted(base_dir.glob("*.json")):
        payload = json.loads(file_path.read_text(encoding="utf-8"))
        replays.append(HarnessReplayCase.model_validate(payload))
    return replays


def run_scenario_case(case: HarnessScenarioCase) -> WorkflowRunResult:
    reset_prompt_trace()
    session_id = _resolve_session_id(case.prompt_selector)
    request = ChatRequest(
        session_id=session_id,
        message=case.message,
        context=ChatContext(
            recent_messages=[
                ChatContextMessage(role=item.role, content=item.content)
                for item in case.recent_messages
            ]
        ),
    )

    with ExitStack() as stack:
        _patch_prompt_registry(stack, case.prompt_publish_state)
        if case.llm_router_payload is not None:
            stack.enter_context(patch.object(settings, "llm_router_enabled", True))
            stack.enter_context(
                patch(
                    "app.services.agents.llm_router.get_model_gateway",
                    lambda: _FakeHarnessLLMGateway(case.llm_router_payload),
                )
            )
        _patch_understand(stack, case.understand_payload)
        _patch_synthesize(stack, case.synthesize_payload)
        stack.enter_context(
            patch(
                "app.services.agents.runtime.retrieve_knowledge",
                _mock_retrieval_hits(case.retrieval_hits),
            )
        )
        stack.enter_context(
            patch(
                "app.services.agents.runtime.run_tools",
                _mock_tools_results(case.tool_results),
            )
        )
        stack.enter_context(
            patch(
                "app.services.agents.answer_check.embed_text",
                _mock_embed_text,
            )
        )
        stack.enter_context(
            patch(
                "app.services.agents.response.generate_answer_with_llm",
                lambda *args, **kwargs: None,
            )
        )
        return run_chat_workflow(
            db=None,  # type: ignore[arg-type]
            tenant_id=uuid4(),
            request=request,
            persisted_state=case.persisted_state,
        )


@dataclass(slots=True)
class HarnessReplayRun:
    case: HarnessReplayCase
    turn_results: list[WorkflowRunResult]


def run_history_replay(case: HarnessReplayCase) -> HarnessReplayRun:
    persisted_state = dict(case.initial_persisted_state)
    recent_messages = [
        ChatContextMessage(role=item.role, content=item.content)
        for item in case.initial_recent_messages
    ]
    turn_results: list[WorkflowRunResult] = []

    for turn in case.turns:
        reset_prompt_trace()
        session_id = _resolve_session_id(turn.prompt_selector)
        request = ChatRequest(
            session_id=session_id,
            message=turn.message,
            context=ChatContext(recent_messages=recent_messages[-6:]),
        )
        with ExitStack() as stack:
            _patch_prompt_registry(stack, turn.prompt_publish_state)
            if turn.llm_router_payload is not None:
                stack.enter_context(patch.object(settings, "llm_router_enabled", True))
                stack.enter_context(
                    patch(
                        "app.services.agents.llm_router.get_model_gateway",
                        lambda: _FakeHarnessLLMGateway(turn.llm_router_payload),
                    )
                )
            _patch_understand(stack, turn.understand_payload)
            _patch_synthesize(stack, turn.synthesize_payload)
            stack.enter_context(
                patch(
                    "app.services.agents.runtime.retrieve_knowledge",
                    _mock_retrieval_hits(turn.retrieval_hits),
                )
            )
            stack.enter_context(
                patch(
                    "app.services.agents.runtime.run_tools",
                    _mock_tools_results(turn.tool_results),
                )
            )
            stack.enter_context(
                patch(
                    "app.services.agents.answer_check.embed_text",
                    _mock_embed_text,
                )
            )
            stack.enter_context(
                patch(
                    "app.services.agents.response.generate_answer_with_llm",
                    lambda *args, **kwargs: None,
                )
            )
            result = run_chat_workflow(
                db=None,  # type: ignore[arg-type]
                tenant_id=uuid4(),
                request=request,
                persisted_state=persisted_state,
            )

        turn_results.append(result)
        persisted_state = result.state_snapshot
        recent_messages.extend(
            [
                ChatContextMessage(role="user", content=turn.message),
                ChatContextMessage(role="assistant", content=result.response.answer),
            ]
        )

    return HarnessReplayRun(case=case, turn_results=turn_results)


def _mock_retrieval_hits(retrieval_hit_specs):
    retrieval_hits = [
        RetrievalHit(
            chunk_id=uuid4(),
            document_id=uuid4(),
            version_id=uuid4(),
            title=hit.title,
            category=hit.category,
            content=hit.content,
            score=hit.score,
            source_type=hit.source_type,  # type: ignore[arg-type]
            source=hit.source,
            updated_at=datetime.now(UTC),
        )
        for hit in retrieval_hit_specs
    ]

    def _run(*args, **kwargs):  # noqa: ANN002, ANN003
        confidence = retrieval_hits[0].score if retrieval_hits else 0.0
        return {
            "retrieval_hits": retrieval_hits,
            "retrieval_confidence": confidence,
        }

    return _run


def _mock_tools_results(tool_result_specs: list[HarnessToolResultSpec]):
    tool_results = [result.model_dump() for result in tool_result_specs]

    def _run(state: dict[str, object]) -> dict[str, object]:
        tool_calls = list(state.get("tool_calls") or [])
        if not tool_results:
            return {
                "tool_results": [],
                "tool_status": "not_needed",
            }

        indexed = {item.tool_name: item for item in tool_result_specs}
        results: list[dict[str, object]] = []
        for tool_call in tool_calls:
            tool_name = str(tool_call.get("tool_name") or "")
            match = indexed.get(tool_name)
            if match is None:
                results.append(_default_failed_result(tool_name))
                continue
            results.append(_to_tool_result(tool_name, match))

        if results and all(result.get("status") == "success" for result in results):
            tool_status = "success"
        elif results and all(result.get("status") == "empty" for result in results):
            tool_status = "empty"
        else:
            tool_status = "failed"

        return {
            "tool_results": results,
            "tool_status": tool_status,
        }

    return _run


def _to_tool_result(tool_name: str, spec: HarnessToolResultSpec) -> dict[str, object]:
    return {
        "tool_name": tool_name,
        "status": spec.status,
        "data": dict(spec.data),
        "error_code": spec.error_code,
        "error_message": spec.error_message,
    }


def _default_failed_result(tool_name: str) -> dict[str, object]:
    return {
        "tool_name": tool_name,
        "status": "failed",
        "data": {},
        "error_code": "mock_tool_not_defined",
        "error_message": f"No harness mock configured for {tool_name}.",
    }


def _mock_embed_text(text: str) -> list[float]:
    topics = detect_query_topics(text)
    if not topics:
        topics = detect_hit_topics(text)

    vector = [1.0 if topic in topics else 0.0 for topic in _MOCK_EMBED_TOPICS]
    if not any(vector):
        vector = [1.0] + [0.0] * (len(_MOCK_EMBED_TOPICS) - 1)

    length = sqrt(sum(value * value for value in vector))
    return [value / length for value in vector]


class _FakeHarnessLLMResponse:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class _FakeHarnessLLMGateway:
    def __init__(self, payload: dict[str, object] | list[dict[str, object]]) -> None:
        if isinstance(payload, list):
            self._payloads = [dict(item) for item in payload]
        else:
            self._payloads = [dict(payload)]
        self._index = 0

    def generate(self, request, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        payload = self._payloads[min(self._index, len(self._payloads) - 1)]
        self._index += 1
        return _FakeHarnessLLMResponse(dumps(payload, ensure_ascii=False))


class _FakeHarnessTextGateway:
    """Fake gateway for free-text LLM calls (e.g. synthesize)."""

    def __init__(self, text: str) -> None:
        self._text = text

    def generate(self, request, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        return _FakeHarnessLLMResponse(self._text)


def _patch_understand(stack: ExitStack, payload: dict[str, object] | None) -> None:
    """Inject a deterministic understand-layer judgement so the LLM understand
    path is exercised in CI without a live model."""
    if payload is None:
        return
    stack.enter_context(patch.object(settings, "agent_understand_llm_enabled", True))
    stack.enter_context(
        patch(
            "app.services.agents.understand.get_model_gateway",
            lambda: _FakeHarnessLLMGateway(payload),
        )
    )


def _patch_synthesize(stack: ExitStack, text: str | None) -> None:
    """Inject a deterministic synthesize-layer reply (free text)."""
    if text is None:
        return
    stack.enter_context(patch.object(settings, "agent_synthesize_llm_enabled", True))
    stack.enter_context(
        patch(
            "app.services.agents.synthesize.get_model_gateway",
            lambda: _FakeHarnessTextGateway(text),
        )
    )


def _resolve_session_id(prompt_selector: str | None):
    if prompt_selector:
        return uuid5(_HARNESS_PROMPT_NAMESPACE, prompt_selector)
    return None


def _patch_prompt_registry(
    stack: ExitStack,
    prompt_publish_state: dict[str, dict[str, object]],
) -> None:
    if not prompt_publish_state:
        return

    previous_registry = get_prompt_registry()
    temp_dir = Path(stack.enter_context(TemporaryDirectory()))
    state_file = temp_dir / "states.json"
    registry = PromptRegistry(
        template_dir=previous_registry.template_dir,
        state_file=state_file,
    )
    current_state = previous_registry._load_state_data()  # noqa: SLF001
    for name, payload in prompt_publish_state.items():
        current_state[name] = dict(payload)
    registry._save_state_data(current_state)  # noqa: SLF001
    set_prompt_registry(registry)
    stack.callback(lambda: set_prompt_registry(previous_registry))
