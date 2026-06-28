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

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    actual_route_status = str(extra_metadata.get("route_status") or "")
    if expectations.route_status and actual_route_status != expectations.route_status:
        failures.append(
            f"expected route_status={expectations.route_status}, got {actual_route_status}"
        )

    actual_route_conflict_reason = str(extra_metadata.get("route_conflict_reason") or "")
    if (
        expectations.route_conflict_contains
        and expectations.route_conflict_contains not in actual_route_conflict_reason
    ):
        failures.append(
            "expected route_conflict_reason to contain "
            f"{expectations.route_conflict_contains!r}, got {actual_route_conflict_reason!r}"
        )

    actual_tool_names = [str(item.get("tool_name")) for item in result.tool_calls]
    if expectations.tool_names != actual_tool_names:
        failures.append(
            f"expected tool_names={expectations.tool_names}, got {actual_tool_names}"
        )

    actual_recovery_path = list(extra_metadata.get("recovery_path") or [])
    if expectations.recovery_path and expectations.recovery_path != actual_recovery_path:
        failures.append(
            f"expected recovery_path={expectations.recovery_path}, got {actual_recovery_path}"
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

    actual_prompt_versions = dict(result.prompt_versions or {})
    for name, version in expectations.prompt_versions.items():
        if actual_prompt_versions.get(name) != version:
            failures.append(
                f"expected prompt_versions[{name}]={version}, got {actual_prompt_versions.get(name)}"
            )

    return failures
