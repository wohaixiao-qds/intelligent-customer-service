"""Phase 3 — LLM-judge baseline runner.

Runs the golden scenario + replay suites through the agent runtime, then scores
each assistant reply with the LLM judge (naturalness/empathy/relevance/
resolution/groundedness). Deterministic in CI via cassette (replay recorded
scores); set ``HARNESS_JUDGE_LLM_MODE=record`` once to (re)capture.

Usage::

    HARNESS_JUDGE_LLM_CASSETTE=docs/baselines/judge-cassette.json \
    HARNESS_JUDGE_LLM_MODE=record python -m scripts.run_judge_baseline
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway
from tests.harness.judge import judge_replay_result, judge_result
from tests.harness.judge_llm import JudgeCassette, judge_reply
from tests.harness.runner import load_history_replays, load_scenarios, run_history_replay, run_scenario_case


@dataclass
class JudgeRow:
    case: str
    turn: int
    action: str
    user_message: str
    reply: str
    quality: dict[str, object] | None
    quality_failures: list[str]


def _build_llm_request(prompt: str) -> LLMRequest:
    return LLMRequest(
        task="judge",
        messages=[
            LLMMessage(role="system", content=prompt),
            LLMMessage(role="user", content="score the reply above"),
        ],
        response_format="json",
        temperature=0.0,
        metadata={"component": "judge_llm"},
    )


def _context_summary(state_snapshot: dict[str, object]) -> str:
    facts = dict(state_snapshot.get("resolved_facts") or {})
    if not facts:
        return "（无）"
    return "; ".join(f"{k}={v}" for k, v in facts.items() if v)


def _citations_text(result) -> str:
    hits = getattr(result, "response", None)
    citations = getattr(hits, "citations", []) if hits else []
    if not citations:
        return "（无）"
    return " / ".join(f"《{c.title}》" for c in citations)


def _score_one(
    *,
    case_name: str,
    turn_index: int,
    result,
    prev_message: str,
    cassette: JudgeCassette | None,
) -> JudgeRow:
    key = f"{case_name}#t{turn_index}"
    quality: dict[str, object] | None = None
    failures: list[str] = []

    if cassette is not None and cassette.has(key):
        scores = cassette.get(key)
    elif cassette is not None and cassette.mode == "replay":
        scores = None  # nothing recorded → leave unscored (don't call LLM)
        # Make a missing cassette key VISIBLE so CI can't silently let quality
        # regress through: surface it as an explicit unscored marker.
        row = JudgeRow(
            case=case_name,
            turn=turn_index,
            action=str(result.response.action),
            user_message=prev_message,
            reply=result.response.answer,
            quality=None,
            quality_failures=[f"{case_name} turn{turn_index}: unscored (cassette miss — re-record)"],
        )
        return row
    else:
        scores = judge_reply(
            user_message=prev_message,
            assistant_reply=result.response.answer,
            context_summary=_context_summary(result.state_snapshot),
            citations=_citations_text(result),
            expected_action=str(result.response.action),
            gateway_fn=get_model_gateway,
            llm_request_factory=_build_llm_request,
        )
        if scores is not None and cassette is not None:
            cassette.record(key, scores)

    if scores is not None:
        quality = scores.as_dict()
        # floors come from the case expectation (quality dict) if present;
        # caller resolves it per-case.

    return JudgeRow(
        case=case_name,
        turn=turn_index,
        action=str(result.response.action),
        user_message=prev_message,
        reply=result.response.answer,
        quality=quality,
        quality_failures=failures,
    )


def run_judge_baseline(cassette: JudgeCassette | None = None) -> dict[str, object]:
    rows: list[JudgeRow] = []
    structural_failures: list[str] = []

    for case in load_scenarios():
        result = run_scenario_case(case)
        structural_failures.extend(
            f"{case.name}: {f}" for f in judge_result(case, result)
        )
        quality_floors = dict(case.expectations.quality or {})
        row = _score_one(
            case_name=case.name,
            turn_index=0,
            result=result,
            prev_message=case.message,
            cassette=cassette,
        )
        _apply_floors(row, quality_floors, case.name, turn=0)
        rows.append(row)

    for case in load_history_replays():
        run = run_history_replay(case)
        structural_failures.extend(judge_replay_result(case, run.turn_results))
        for index, (turn, result) in enumerate(zip(case.turns, run.turn_results, strict=True)):
            quality_floors = dict(turn.expectations.quality or {}) if turn.expectations else {}
            row = _score_one(
                case_name=case.name,
                turn_index=index,
                result=result,
                prev_message=turn.message,
                cassette=cassette,
            )
            _apply_floors(row, quality_floors, case.name, turn=index)
            rows.append(row)

    scored = [r for r in rows if r.quality is not None]
    averages: dict[str, float] = {}
    for dim in ("naturalness", "empathy", "relevance", "resolution", "groundedness"):
        values = [float(r.quality.get(dim, 0.0)) for r in scored]
        averages[dim] = round(sum(values) / len(values), 3) if values else 0.0

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "scored": len(scored),
        "total": len(rows),
        "structural_failures": structural_failures,
        "quality_averages": averages,
        "rows": [asdict(r) for r in rows],
    }


def _apply_floors(row: JudgeRow, floors: dict[str, float], case: str, *, turn: int) -> None:
    from tests.harness.judge_llm import DIMENSIONS

    if not floors or row.quality is None:
        return
    for dim in DIMENSIONS:
        floor = floors.get(dim)
        if floor is None:
            continue
        value = float(row.quality.get(dim, 0.0))
        if value < floor:
            row.quality_failures.append(
                f"{case} turn{turn}: quality[{dim}]={value:.2f} < floor {floor:.2f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the LLM-judge baseline.")
    parser.add_argument("--out", default=None, help="Output JSON path.")
    parser.add_argument(
        "--cassette",
        default=None,
        help="Judge cassette path (defaults to settings.harness_judge_llm_cassette).",
    )
    parser.add_argument(
        "--mode",
        default=None,
        choices=["replay", "record"],
        help="Cassette mode (defaults to settings.harness_judge_llm_mode).",
    )
    args = parser.parse_args()

    cassette_path = args.cassette or settings.harness_judge_llm_cassette
    cassette_mode = args.mode or settings.harness_judge_llm_mode
    cassette = (
        JudgeCassette.load(Path(cassette_path), mode=cassette_mode)
        if cassette_path
        else None
    )

    report = run_judge_baseline(cassette=cassette)
    out_path = Path(args.out) if args.out else Path("docs/baselines/judge-baseline-latest.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if cassette is not None and cassette.mode == "record":
        cassette.save()

    print(f"judge baseline -> {out_path}")
    print(f"  scored {report['scored']}/{report['total']} rows")
    print("  averages:", report["quality_averages"])
    if report["structural_failures"]:
        print(f"  structural failures: {len(report['structural_failures'])}")
    quality_fails = [f for row in report["rows"] for f in row["quality_failures"]]
    if quality_fails:
        print(f"  quality floor failures: {len(quality_fails)}")
        for line in quality_fails[:5]:
            print("   ", line)


if __name__ == "__main__":
    main()
