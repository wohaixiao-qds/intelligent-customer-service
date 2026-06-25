from app.services.agents.evidence import judge_evidence


def test_evidence_judge_marks_missing_hits_as_insufficient() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [],
            "retrieval_confidence": 0.0,
        }
    )

    assert state["evidence_status"] == "insufficient"
    assert state["confidence_level"] == "low"
    assert state["next_action"] == "clarify"


def test_evidence_judge_marks_low_confidence_hits_as_insufficient() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [object()],
            "retrieval_confidence": 0.42,
        }
    )

    assert state["evidence_status"] == "insufficient"
    assert state["confidence_level"] == "low"
    assert state["response_mode"] == "direct_response"


def test_evidence_judge_allows_sufficient_hits() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [object(), object()],
            "retrieval_confidence": 0.73,
            "retrieval_trace": {"hit_count": 2, "has_conflict": False},
            "decision_reason": "进入检索流程。",
        }
    )

    assert state["evidence_status"] == "sufficient"
    assert state["confidence_level"] == "medium"


def test_evidence_judge_marks_high_confidence_hits_as_sufficient() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [object()],
            "retrieval_confidence": 0.91,
        }
    )

    assert state["evidence_status"] == "sufficient"
    assert state["confidence_level"] == "high"


def test_evidence_judge_marks_conflict_hits_as_insufficient() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [object(), object()],
            "retrieval_confidence": 0.74,
            "retrieval_trace": {"hit_count": 2, "has_conflict": True},
        }
    )

    assert state["evidence_status"] == "insufficient"
    assert state["next_action"] == "clarify"
    assert "接近候选" in state["decision_reason"]


def test_evidence_judge_marks_single_medium_hit_as_insufficient() -> None:
    state = judge_evidence(
        {
            "retrieval_hits": [object()],
            "retrieval_confidence": 0.73,
            "retrieval_trace": {"hit_count": 1, "has_conflict": False},
        }
    )

    assert state["evidence_status"] == "insufficient"
    assert state["next_action"] == "clarify"
    assert "单条中等置信证据" in state["decision_reason"]
