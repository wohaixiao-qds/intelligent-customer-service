from __future__ import annotations

import json
from pathlib import Path

from app.schemas.knowledge import KnowledgeCreate

BASE_DIR = Path(__file__).resolve().parents[1] / "scripts" / "data"
ROOT_DIR = Path(__file__).resolve().parents[2]
DEMO_KNOWLEDGE_FILE = BASE_DIR / "demo_knowledge.json"
DEMO_QUESTIONS_FILE = BASE_DIR / "demo_questions.json"
GOLDEN_CASES_FILE = ROOT_DIR / "eval" / "golden_cases.json"


def test_demo_knowledge_dataset_has_enterprise_scale() -> None:
    payload = json.loads(DEMO_KNOWLEDGE_FILE.read_text(encoding="utf-8"))
    documents = [KnowledgeCreate.model_validate(item) for item in payload]

    assert 20 <= len(documents) <= 30
    assert any(item.category == "policy" for item in documents)
    assert any(item.category == "campaign" for item in documents)
    assert any(item.category == "product" for item in documents)
    assert any(item.category == "sop" for item in documents)
    assert len({item.title for item in documents}) == len(documents)


def test_demo_questions_cover_core_runtime_paths() -> None:
    payload = json.loads(DEMO_QUESTIONS_FILE.read_text(encoding="utf-8"))

    assert len(payload) >= 10
    actions = {item["expected_action"] for item in payload}
    scenarios = {item["expected_scenario"] for item in payload}

    assert {"reply", "clarify", "handoff"} <= actions
    assert "order_tracking" in scenarios
    assert "refund_progress" in scenarios
    assert "after_sales_apply" in scenarios
    assert "complaint_escalation" in scenarios


def test_golden_cases_cover_rag_eval_scope() -> None:
    payload = json.loads(GOLDEN_CASES_FILE.read_text(encoding="utf-8"))

    assert 20 <= len(payload) <= 30
    assert len({item["id"] for item in payload}) == len(payload)
    assert len({item["question"] for item in payload}) == len(payload)

    buckets = {item["bucket"] for item in payload}
    assert {"refund", "campaign", "product", "sop", "sensitive"} <= buckets

    low_confidence_cases = [item for item in payload if item["expected_low_confidence"]]
    assert len(low_confidence_cases) >= 2

    reply_cases = [item for item in payload if item["expected_action"] == "reply"]
    assert reply_cases
    assert all(item["expected_citation_titles"] for item in reply_cases)
