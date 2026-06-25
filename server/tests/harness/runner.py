from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from app.schemas.chat import ChatContext, ChatContextMessage, ChatRequest
from app.schemas.retrieval import RetrievalHit
from app.services.agent_workflow import WorkflowRunResult, run_chat_workflow
from tests.harness.schema import (
    HarnessReplayCase,
    HarnessScenarioCase,
    HarnessToolResultSpec,
    replay_dir,
    scenario_dir,
)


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
    request = ChatRequest(
        session_id=uuid4(),
        message=case.message,
        context=ChatContext(
            recent_messages=[
                ChatContextMessage(role=item.role, content=item.content)
                for item in case.recent_messages
            ]
        ),
    )

    with (
        patch(
            "app.services.agents.runtime.retrieve_knowledge",
            _mock_retrieval_hits(case.retrieval_hits),
        ),
        patch(
            "app.services.agents.runtime.run_tools",
            _mock_tools_results(case.tool_results),
        ),
    ):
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
        request = ChatRequest(
            session_id=uuid4(),
            message=turn.message,
            context=ChatContext(recent_messages=recent_messages[-6:]),
        )
        with (
            patch(
                "app.services.agents.runtime.retrieve_knowledge",
                _mock_retrieval_hits(turn.retrieval_hits),
            ),
            patch(
                "app.services.agents.runtime.run_tools",
                _mock_tools_results(turn.tool_results),
            ),
        ):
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
