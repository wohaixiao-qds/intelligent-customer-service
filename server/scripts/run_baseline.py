"""Harness-first baseline reporter (Phase 0.2 / 0.3).

Runs the golden scenario + replay suites under the instrumented runtime and
emits a structured baseline report: per-case structural pass/fail, per-turn
latency (summed trace-node durations), LLM call count, token cost, answer
length. This is the acceptance line every later LLM-architecture change is
measured against.

Usage::

    python -m scripts.run_baseline                  # prints + writes latest
    python -m scripts.run_baseline --out PATH.json  # custom out path

The report is deterministic given cassettes; with the default mock backend
LLM call counts are zero — itself a valid baseline signal.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from tests.harness.judge import judge_replay_result, judge_result
from tests.harness.runner import load_history_replays, load_scenarios, run_history_replay, run_scenario_case


@dataclass
class TurnMetric:
    turn_index: int
    action: str
    intent: str | None
    answer_chars: int
    latency_ms: int
    llm_call_count: int
    total_tokens: int
    failures: list[str] = field(default_factory=list)


@dataclass
class CaseMetric:
    name: str
    kind: str  # "scenario" | "replay"
    passed: bool
    turn_count: int
    total_latency_ms: int
    total_llm_calls: int
    total_tokens: int
    turns: list[TurnMetric]


def _metrics_from_result(result, *, failures: list[str], turn_index: int) -> TurnMetric:
    trace_nodes = getattr(result, "trace_nodes", []) or []
    latency = sum(int(getattr(node, "duration_ms", 0) or 0) for node in trace_nodes)
    llm_calls = list(getattr(result, "llm_calls", []) or [])
    tokens = sum(int((call.get("usage") or {}).get("total_tokens", 0)) for call in llm_calls)
    return TurnMetric(
        turn_index=turn_index,
        action=str(result.response.action),
        intent=getattr(result, "intent", None),
        answer_chars=len(result.response.answer or ""),
        latency_ms=latency,
        llm_call_count=len(llm_calls),
        total_tokens=tokens,
        failures=failures,
    )


def _run_scenarios() -> list[CaseMetric]:
    cases: list[CaseMetric] = []
    for case in load_scenarios():
        result = run_scenario_case(case)
        failures = judge_result(case, result)
        turn = _metrics_from_result(result, failures=failures, turn_index=0)
        cases.append(
            CaseMetric(
                name=case.name,
                kind="scenario",
                passed=not failures,
                turn_count=1,
                total_latency_ms=turn.latency_ms,
                total_llm_calls=turn.llm_call_count,
                total_tokens=turn.total_tokens,
                turns=[turn],
            )
        )
    return cases


def _run_replays() -> list[CaseMetric]:
    cases: list[CaseMetric] = []
    for case in load_history_replays():
        run = run_history_replay(case)
        failures = judge_replay_result(case, run.turn_results)
        turn_metrics: list[TurnMetric] = []
        for index, result in enumerate(run.turn_results):
            turn_failures = [f for f in failures if f.startswith(f"turn {index + 1}:")]
            turn_metrics.append(
                _metrics_from_result(result, failures=turn_failures, turn_index=index)
            )
        cases.append(
            CaseMetric(
                name=case.name,
                kind="replay",
                passed=not failures,
                turn_count=len(turn_metrics),
                total_latency_ms=sum(t.latency_ms for t in turn_metrics),
                total_llm_calls=sum(t.llm_call_count for t in turn_metrics),
                total_tokens=sum(t.total_tokens for t in turn_metrics),
                turns=turn_metrics,
            )
        )
    return cases


def build_report() -> dict[str, object]:
    cases = _run_scenarios() + _run_replays()
    total_cases = len(cases)
    passed_cases = sum(1 for case in cases if case.passed)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": {
            "total_cases": total_cases,
            "passed": passed_cases,
            "failed": total_cases - passed_cases,
            "pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0.0,
            "total_llm_calls": sum(c.total_llm_calls for c in cases),
            "total_tokens": sum(c.total_tokens for c in cases),
        },
        "cases": [asdict(case) for case in cases],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the harness-first baseline report.")
    parser.add_argument(
        "--out",
        default=None,
        help="Output JSON path. Defaults to docs/baselines/baseline-latest.json.",
    )
    args = parser.parse_args()

    report = build_report()
    out_path = Path(args.out) if args.out else (Path("docs/baselines/baseline-latest.json"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = report["summary"]
    assert isinstance(summary, dict)
    print(f"baseline → {out_path}")
    print(
        f"  cases: {summary['passed']}/{summary['total_cases']} passed "
        f"({summary['pass_rate']:.1%})"
    )
    print(f"  llm_calls: {summary['total_llm_calls']}  tokens: {summary['total_tokens']}")
    for case in report["cases"]:
        flag = "OK " if case["passed"] else "FAIL"
        print(f"  [{flag}] {case['kind']:<8} {case['name']}")


if __name__ == "__main__":
    main()
