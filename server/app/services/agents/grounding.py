"""Citation grounding — structural anti-hallucination guard (Phase 4).

The synthesize layer rewrites the deterministic draft into natural language.
That rewrite can invent *specifics* (amounts, dates, order IDs, SLAs) that
were not in the retrieved evidence. This guard extracts the digit runs from
the final answer and checks each one traces back to the evidence (draft +
retrieved chunks + resolved facts). Any answer digit absent from the evidence
is treated as a likely hallucination → revert to the deterministic draft,
downgrade confidence, and tag the risk.

Why digits: numbers are the highest-stakes hallucination class (a wrong refund
amount or ETA is a real incident) and they are precise to check. Faithful
rephrasing derives its digits from the draft, so the check has high precision.

Contract:
- Fires only when retrieval evidence exists (knowledge-answer path). Locked
  replies (boundary/handoff) and zero-evidence turns are left untouched.
- Returns ``{}`` when the answer is grounded or when grounding doesn't apply.
"""

from __future__ import annotations

import re

from app.services.agents.state import AgentState

_DIGIT_RUN = re.compile(r"\d+")
# Trivial single-digit ordinals/list markers are too noisy to flag on their own
# (e.g. "1)" bullet, "一下"). A hallucination must be either multi-digit, or a
# single digit that co-occurs with other hallucinated digits (a cluster signals
# a fabricated specific like "3-5" vs evidence "1-2").
_TRIVIAL_SINGLE = {"0", "1", "2"}


def apply_grounding(state: AgentState) -> AgentState:
    hits = list(state.get("retrieval_hits") or [])
    if not hits:
        return {}

    answer = str(state.get("answer") or "")
    draft = str(state.get("draft_answer") or "")
    # If synthesize never ran / answer == draft, nothing to ground.
    if not answer or answer == draft:
        return {}

    evidence_text = draft + "\n" + _evidence_text(hits, state)
    evidence_digits = set(_DIGIT_RUN.findall(evidence_text))
    answer_digits = set(_DIGIT_RUN.findall(answer))
    hallucinated = answer_digits - evidence_digits

    if not _is_meaningful_hallucination(hallucinated):
        return {}

    confidence = float(state.get("confidence") or 0.5)
    risk_tags = list(state.get("risk_tags") or [])
    if "possible_hallucination" not in risk_tags:
        risk_tags.append("possible_hallucination")
    return {
        "answer": draft,  # revert to the deterministic, grounded draft
        "draft_answer": draft,
        "confidence": min(confidence, 0.45),
        "risk_tags": risk_tags,
        "decision_reason": (
            f"Grounding 校验：回复含证据外数字 {sorted(hallucinated)}，已回退草稿。"
        ),
    }


def _evidence_text(hits: list, state: AgentState) -> str:
    parts = [str(getattr(hit, "content", "") or "") for hit in hits[:3]]
    facts = dict(state.get("resolved_facts") or {})
    parts.extend(str(value) for value in facts.values() if value not in (None, ""))
    return "\n".join(p for p in parts if p)


def _is_meaningful_hallucination(hallucinated: set[str]) -> bool:
    """Filter out trivial single-digit noise; keep real specific drift."""
    if not hallucinated:
        return False
    multi_digit = {run for run in hallucinated if len(run) >= 2}
    if multi_digit:
        return True
    # Only single trivial digits (e.g. {"1"}) → likely formatting, ignore.
    non_trivial_single = hallucinated - _TRIVIAL_SINGLE
    # A cluster of 2+ single digits (e.g. {"3","5"}) suggests a fabricated
    # number range like "3-5" vs evidence "1-2".
    return len(non_trivial_single) >= 1 or len(hallucinated) >= 2
