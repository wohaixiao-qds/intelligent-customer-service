from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chat import FeedbackRecord, ResponseLog, SessionRecord, ToolCallLog
from app.schemas.eval import (
    EvalDailyPoint,
    EvalMetricsPayload,
    EvalMetricsSummary,
    EvalScenarioMetric,
)

NEGATIVE_FEEDBACK_TYPES = {"unhelpful", "needs_fix", "incorrect"}


def get_eval_metrics(
    db: Session,
    tenant_id: UUID,
    *,
    window_days: int = 7,
) -> EvalMetricsPayload:
    bounded_window_days = max(1, min(window_days, 90))
    now = datetime.now(UTC)
    start_at = now - timedelta(days=bounded_window_days - 1)
    start_day = start_at.date()

    sessions = db.scalars(
        select(SessionRecord).where(
            SessionRecord.tenant_id == tenant_id,
            SessionRecord.updated_at >= start_at,
        )
    ).all()
    responses = db.scalars(
        select(ResponseLog)
        .join(SessionRecord, ResponseLog.session_id == SessionRecord.id)
        .where(
            SessionRecord.tenant_id == tenant_id,
            ResponseLog.created_at >= start_at,
        )
    ).all()
    tool_calls = db.scalars(
        select(ToolCallLog)
        .join(SessionRecord, ToolCallLog.session_id == SessionRecord.id)
        .where(
            SessionRecord.tenant_id == tenant_id,
            ToolCallLog.created_at >= start_at,
        )
    ).all()
    feedbacks = db.scalars(
        select(FeedbackRecord)
        .join(SessionRecord, FeedbackRecord.session_id == SessionRecord.id)
        .where(
            SessionRecord.tenant_id == tenant_id,
            FeedbackRecord.created_at >= start_at,
        )
    ).all()

    action_counts = Counter(response.action for response in responses)
    total_responses = len(responses)
    total_tool_calls = len(tool_calls)
    tool_success_count = sum(1 for item in tool_calls if item.result_status == "success")
    negative_feedback_count = sum(
        1 for item in feedbacks if item.feedback_type in NEGATIVE_FEEDBACK_TYPES
    )
    avg_confidence = _average_decimal(response.confidence for response in responses)

    daily_buckets: dict[date, dict[str, int]] = {
        day: {
            "response_count": 0,
            "handoff_count": 0,
            "tool_success_count": 0,
            "negative_feedback_count": 0,
        }
        for day in _iter_days(start_day, now.date())
    }
    for response in responses:
        bucket = daily_buckets.get(response.created_at.date())
        if bucket is None:
            continue
        bucket["response_count"] += 1
        if response.action == "handoff":
            bucket["handoff_count"] += 1
    for tool_call in tool_calls:
        bucket = daily_buckets.get(tool_call.created_at.date())
        if bucket is None:
            continue
        if tool_call.result_status == "success":
            bucket["tool_success_count"] += 1
    for feedback in feedbacks:
        bucket = daily_buckets.get(feedback.created_at.date())
        if bucket is None:
            continue
        if feedback.feedback_type in NEGATIVE_FEEDBACK_TYPES:
            bucket["negative_feedback_count"] += 1

    scenario_buckets: dict[str, list[ResponseLog]] = defaultdict(list)
    for response in responses:
        scenario = str((response.extra_metadata or {}).get("scenario") or "unknown_qa")
        scenario_buckets[scenario].append(response)

    return EvalMetricsPayload(
        window_days=bounded_window_days,
        generated_at=now,
        summary=EvalMetricsSummary(
            total_sessions=len(sessions),
            total_responses=total_responses,
            reply_count=action_counts.get("reply", 0),
            clarify_count=action_counts.get("clarify", 0),
            handoff_count=action_counts.get("handoff", 0),
            handoff_rate=_safe_rate(action_counts.get("handoff", 0), total_responses),
            clarify_rate=_safe_rate(action_counts.get("clarify", 0), total_responses),
            avg_confidence=avg_confidence,
            tool_call_count=total_tool_calls,
            tool_success_rate=_safe_rate(tool_success_count, total_tool_calls),
            feedback_count=len(feedbacks),
            negative_feedback_count=negative_feedback_count,
            negative_feedback_rate=_safe_rate(negative_feedback_count, len(feedbacks)),
        ),
        daily=[
            EvalDailyPoint(
                date=day.isoformat(),
                response_count=counts["response_count"],
                handoff_count=counts["handoff_count"],
                tool_success_count=counts["tool_success_count"],
                negative_feedback_count=counts["negative_feedback_count"],
            )
            for day, counts in sorted(daily_buckets.items())
        ],
        scenario_breakdown=[
            EvalScenarioMetric(
                scenario=scenario,
                response_count=len(items),
                handoff_count=sum(1 for item in items if item.action == "handoff"),
                avg_confidence=_average_decimal(item.confidence for item in items),
            )
            for scenario, items in sorted(
                scenario_buckets.items(),
                key=lambda pair: (-len(pair[1]), pair[0]),
            )
        ],
    )


def _average_decimal(values: list[Decimal | None]) -> float:
    normalized = [float(value or 0) for value in values]
    if not normalized:
        return 0.0
    return round(sum(normalized) / len(normalized), 4)


def _safe_rate(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 4)


def _iter_days(start_day: date, end_day: date) -> list[date]:
    current = start_day
    days: list[date] = []
    while current <= end_day:
        days.append(current)
        current += timedelta(days=1)
    return days
