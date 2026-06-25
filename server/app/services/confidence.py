from __future__ import annotations

from typing import Literal

from app.policies.rules import CONFIDENCE_POLICY

ConfidenceLevel = Literal["high", "medium", "low"]


def classify_confidence(score: float) -> ConfidenceLevel:
    high_threshold = float(CONFIDENCE_POLICY["high_threshold"])
    low_threshold = float(CONFIDENCE_POLICY["low_threshold"])

    if score >= high_threshold:
        return "high"
    if score >= low_threshold:
        return "medium"
    return "low"
