"""Phase 3 — LLM-judge parse + cassette replay tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from tests.harness.judge_llm import (
    DIMENSIONS,
    JudgeCassette,
    JudgeScores,
    judge_reply,
    parse_judge_output,
)


def _resp(payload: str) -> SimpleNamespace:
    return SimpleNamespace(output_text=payload)


def test_parse_clean_json() -> None:
    text = '{"naturalness":0.9,"empathy":0.8,"relevance":1.0,"resolution":0.7,"groundedness":0.85,"reason":"好"}'
    scores = parse_judge_output(text)
    assert scores is not None
    assert scores.naturalness == 0.9
    assert scores.relevance == 1.0
    assert scores.reason == "好"


def test_parse_strips_think_tags_and_prose() -> None:
    text = (
        "<think>让我想想</think>\n"
        "好的，评分如下：\n"
        '{"naturalness":0.8,"empathy":0.7,"relevance":0.9,"resolution":0.6,"groundedness":0.5,"reason":"ok"}\n'
        "完毕"
    )
    scores = parse_judge_output(text)
    assert scores is not None
    assert scores.naturalness == 0.8
    assert scores.groundedness == 0.5


def test_parse_clamps_out_of_range() -> None:
    scores = parse_judge_output(
        '{"naturalness":1.5,"empathy":-0.3,"relevance":0.9,"resolution":0.9,"groundedness":0.9}'
    )
    assert scores is not None
    assert scores.naturalness == 1.0
    assert scores.empathy == 0.0


def test_parse_invalid_returns_none() -> None:
    assert parse_judge_output("not json at all") is None
    assert parse_judge_output('{"unrelated": true}') is not None  # missing → 0.0
    assert parse_judge_output("") is None


def test_passes_respects_floors() -> None:
    scores = JudgeScores(0.4, 0.8, 0.9, 0.7, 0.6)
    assert scores.passes({"naturalness": 0.5}) == [
        "quality[naturalness]=0.40 < floor 0.50"
    ]
    assert scores.passes({"empathy": 0.5}) == []
    assert scores.passes(None) == []


def test_judge_reply_uses_gateway_and_prompt(tmp_path) -> None:
    captured: dict[str, object] = {}

    def gateway_fn():
        class _G:
            def generate(self, request):
                captured["prompt"] = request.messages[0].content
                return _resp(
                    '{"naturalness":0.9,"empathy":0.8,"relevance":1.0,"resolution":0.8,"groundedness":0.9,"reason":"ok"}'
                )

        return _G()

    def factory(prompt):
        captured["used"] = True
        return SimpleNamespace(messages=[SimpleNamespace(content=prompt)])

    scores = judge_reply(
        user_message="订单号 A12345",
        assistant_reply="您是想查物流还是退款？",
        expected_action="clarify",
        gateway_fn=gateway_fn,
        llm_request_factory=factory,
    )
    assert scores is not None
    assert scores.relevance == 1.0
    assert "评审员" in str(captured["prompt"])
    # MAJOR-1 regression: expected_action must reach the prompt
    assert "clarify" in str(captured["prompt"])


def test_judge_reply_fail_safe_on_gateway_error() -> None:
    def raising_gateway():
        class _G:
            def generate(self, request):
                raise OSError("down")

        return _G()

    scores = judge_reply(
        user_message="hi",
        assistant_reply="hi",
        gateway_fn=raising_gateway,
        llm_request_factory=lambda p: SimpleNamespace(messages=[]),
    )
    assert scores is None


def test_cassette_record_then_replay(tmp_path) -> None:
    path = tmp_path / "judge.json"
    rec = JudgeCassette.load(path, mode="record")
    assert not rec.has("case#t0")
    rec.record("case#t0", JudgeScores(0.8, 0.7, 0.9, 0.6, 0.5, reason="x"))
    rec.save()
    assert path.exists()

    replay = JudgeCassette.load(path, mode="replay")
    assert replay.has("case#t0")
    scores = replay.get("case#t0")
    assert scores is not None
    assert scores.naturalness == 0.8
    # replay mode does not record
    replay.record("case#t1", JudgeScores(0.1, 0.1, 0.1, 0.1, 0.1))
    assert replay.get("case#t1") is None


def test_dimensions_complete() -> None:
    assert DIMENSIONS == (
        "naturalness",
        "empathy",
        "relevance",
        "resolution",
        "groundedness",
    )
