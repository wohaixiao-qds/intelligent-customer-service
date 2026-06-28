"""LLM-judge dimension for the harness (Phase 3).

Scores an assistant reply against a rubric (naturalness, empathy, relevance,
resolution, groundedness) via a single LLM call. Deterministic in CI through a
cassette: record once (HARNESS_JUDGE_LLM_CASSETTE absent or "record"), replay
on subsequent runs.

Kept dependency-light: uses the app prompt registry + a gateway factory passed
in by the caller so tests can inject a fake. Robust JSON parsing handles local
model quirks (<think> tags, prose around JSON).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

from app.prompts import render_prompt

DIMENSIONS = ("naturalness", "empathy", "relevance", "resolution", "groundedness")


@dataclass(slots=True)
class JudgeScores:
    naturalness: float
    empathy: float
    relevance: float
    resolution: float
    groundedness: float
    reason: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "naturalness": self.naturalness,
            "empathy": self.empathy,
            "relevance": self.relevance,
            "resolution": self.resolution,
            "groundedness": self.groundedness,
            "reason": self.reason,
        }

    def passes(
        self,
        minimums: dict[str, float] | None = None,
    ) -> list[str]:
        """Return failure strings for any dimension below its floor."""
        floors = minimums or {}
        failures: list[str] = []
        for dim in DIMENSIONS:
            floor = floors.get(dim)
            if floor is None:
                continue
            value = float(getattr(self, dim))
            if value < floor:
                failures.append(
                    f"quality[{dim}]={value:.2f} < floor {floor:.2f}"
                )
        return failures


class _GatewayLike(Protocol):
    def generate(self, request: Any) -> Any: ...


def judge_reply(
    *,
    user_message: str,
    assistant_reply: str,
    context_summary: str = "（无）",
    citations: str = "（无）",
    expected_action: str = "",
    gateway_fn: Callable[[], _GatewayLike],
    llm_request_factory: Callable[[str], Any],
) -> JudgeScores | None:
    """Call the LLM judge; return parsed scores or ``None`` on any failure."""
    try:
        prompt = render_prompt(
            "judge_llm",
            user_message=user_message,
            context_summary=context_summary,
            assistant_reply=assistant_reply,
            citations=citations,
            expected_action=expected_action,
        )
        response = gateway_fn().generate(llm_request_factory(prompt))
    except Exception:
        return None
    return parse_judge_output(getattr(response, "output_text", "") or "")


def parse_judge_output(output_text: str) -> JudgeScores | None:
    payload = _extract_json_object(output_text)
    if not isinstance(payload, dict):
        return None
    try:
        return JudgeScores(
            naturalness=_clamp(payload.get("naturalness")),
            empathy=_clamp(payload.get("empathy")),
            relevance=_clamp(payload.get("relevance")),
            resolution=_clamp(payload.get("resolution")),
            groundedness=_clamp(payload.get("groundedness")),
            reason=str(payload.get("reason") or ""),
        )
    except (TypeError, ValueError):
        return None


def _clamp(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _extract_json_object(output_text: str) -> Any:
    if not output_text:
        return None
    cleaned = re.sub(r"<think>.*?</think>", " ", output_text, flags=re.DOTALL)
    try:
        return json.loads(cleaned.strip())
    except (ValueError, TypeError):
        pass
    start = cleaned.find("{")
    while start != -1:
        depth = 0
        for index in range(start, len(cleaned)):
            char = cleaned[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(cleaned[start : index + 1])
                    except (ValueError, TypeError):
                        break
        start = cleaned.find("{", start + 1)
    return None


@dataclass(slots=True)
class JudgeCassette:
    """Deterministic record/replay of judge scores keyed by case+turn.

    Mode:
      - "replay" (default if cassette file exists): serve recorded scores,
        raise if a key is missing.
      - "record": call the LLM, append new scores to the in-memory dict.
    """

    path: Path
    mode: str = "replay"
    entries: dict[str, JudgeScores] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path, *, mode: str) -> "JudgeCassette":
        entries: dict[str, JudgeScores] = {}
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            for key, value in (raw.get("entries") or {}).items():
                entries[key] = JudgeScores(
                    naturalness=float(value.get("naturalness", 0.0)),
                    empathy=float(value.get("empathy", 0.0)),
                    relevance=float(value.get("relevance", 0.0)),
                    resolution=float(value.get("resolution", 0.0)),
                    groundedness=float(value.get("groundedness", 0.0)),
                    reason=str(value.get("reason") or ""),
                )
        return cls(path=path, mode=mode, entries=entries)

    def has(self, key: str) -> bool:
        return self.mode == "replay" and key in self.entries

    def get(self, key: str) -> JudgeScores | None:
        return self.entries.get(key)

    def record(self, key: str, scores: JudgeScores) -> None:
        if self.mode != "record":
            return
        self.entries[key] = scores

    def save(self) -> None:
        payload = {
            "entries": {
                key: value.as_dict() for key, value in self.entries.items()
            }
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
