from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class EvalMetricsSummary(BaseModel):
    total_sessions: int
    total_responses: int
    reply_count: int
    clarify_count: int
    handoff_count: int
    handoff_rate: float
    clarify_rate: float
    avg_confidence: float
    tool_call_count: int
    tool_success_rate: float
    feedback_count: int
    negative_feedback_count: int
    negative_feedback_rate: float


class EvalDailyPoint(BaseModel):
    date: str
    response_count: int
    handoff_count: int
    tool_success_count: int
    negative_feedback_count: int


class EvalScenarioMetric(BaseModel):
    scenario: str
    response_count: int
    handoff_count: int
    avg_confidence: float = Field(ge=0.0, le=1.0)


class EvalMetricsPayload(BaseModel):
    window_days: int
    generated_at: datetime
    summary: EvalMetricsSummary
    daily: list[EvalDailyPoint]
    scenario_breakdown: list[EvalScenarioMetric]
