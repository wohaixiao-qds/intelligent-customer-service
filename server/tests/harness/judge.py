from __future__ import annotations

from app.services.agent_workflow import WorkflowRunResult
from tests.harness.schema import HarnessExpectation, HarnessReplayCase, HarnessScenarioCase


def judge_result(case: HarnessScenarioCase, result: WorkflowRunResult) -> list[str]:
    return _judge_expectations(case.expectations, result)


def judge_replay_result(
    case: HarnessReplayCase,
    results: list[WorkflowRunResult],
) -> list[str]:
    failures: list[str] = []
    if len(results) != len(case.turns):
        failures.append(f"expected {len(case.turns)} turns, got {len(results)}")
        return failures

    for index, (turn, result) in enumerate(zip(case.turns, results, strict=True), start=1):
        if turn.expectations is None:
            continue
        turn_failures = _judge_expectations(turn.expectations, result)
        failures.extend(f"turn {index}: {failure}" for failure in turn_failures)

    return failures


def _judge_expectations(
    expectations: HarnessExpectation,
    result: WorkflowRunResult,
) -> list[str]:
    failures: list[str] = []

    if result.response.action != expectations.action:
        failures.append(
            f"expected action={expectations.action}, got {result.response.action}"
        )

    if expectations.intent and result.intent != expectations.intent:
        failures.append(f"expected intent={expectations.intent}, got {result.intent}")

    if expectations.scenario and result.scenario != expectations.scenario:
        failures.append(f"expected scenario={expectations.scenario}, got {result.scenario}")

    actual_tool_names = [str(item.get("tool_name")) for item in result.tool_calls]
    if expectations.tool_names != actual_tool_names:
        failures.append(
            f"expected tool_names={expectations.tool_names}, got {actual_tool_names}"
        )

    citation_titles = [citation.title for citation in result.response.citations]
    for title in expectations.required_citations:
        if title not in citation_titles:
            failures.append(f"required citation missing: {title}")

    for title in expectations.forbidden_citations:
        if title in citation_titles:
            failures.append(f"forbidden citation present: {title}")

    for fragment in expectations.answer_contains:
        if fragment not in result.response.answer:
            failures.append(f"answer missing fragment: {fragment}")

    if expectations.risk_level and result.risk_level != expectations.risk_level:
        failures.append(
            f"expected risk_level={expectations.risk_level}, got {result.risk_level}"
        )

    return failures
