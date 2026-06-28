from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from tests.harness.schema import (
    HarnessExpectation,
    HarnessRetrievalHitSpec,
    HarnessScenarioCase,
    HarnessToolResultSpec,
)

ROOT_DIR = Path(__file__).resolve().parents[3]
AFTER_SALES_EVAL_FILE = (
    ROOT_DIR / "docs" / "after-sales" / "after-sales-eval-first-batch.json"
)
AFTER_SALES_KNOWLEDGE_DIR = ROOT_DIR / "docs" / "after-sales" / "knowledge"

_KNOWLEDGE_SOURCES: dict[str, tuple[str, str]] = {
    "售后申请入口与适用范围说明": ("K001-after-sales-entry-and-scope.md", "sop"),
    "退货换货条件与限制规则": ("K002-return-and-exchange-rules.md", "policy"),
    "保修范围、维修条件与非保情形说明": ("K003-warranty-and-repair-rules.md", "policy"),
    "售后申请所需材料与凭证要求": ("K004-after-sales-material-requirements.md", "policy"),
    "退回寄送、打包规范与处理时效说明": ("K005-reverse-logistics-and-timeline.md", "sop"),
    "售后进度异常、拒保争议与升级处理说明": (
        "K006-after-sales-progress-dispute-and-escalation.md",
        "sop",
    ),
}


class AfterSalesEvalCase(BaseModel):
    id: str
    bucket: str
    question: str
    expected_action: str
    expected_intent: str | None = None
    expected_scenario: str
    expected_route_status: str | None = None
    expected_route_conflict_contains: str | None = None
    current_testability: str
    manual_page_testable: bool = True
    expected_retrieval_titles: list[str] = Field(default_factory=list)
    expected_citation_titles: list[str] = Field(default_factory=list)
    expected_low_confidence: bool = False
    expected_recovery_path: list[str] = Field(default_factory=list)
    notes: str = ""


def load_after_sales_eval_scenarios() -> list[HarnessScenarioCase]:
    payload = json.loads(AFTER_SALES_EVAL_FILE.read_text(encoding="utf-8"))
    eval_cases = [AfterSalesEvalCase.model_validate(item) for item in payload]
    return [_to_harness_case(case) for case in eval_cases]


def _to_harness_case(case: AfterSalesEvalCase) -> HarnessScenarioCase:
    return HarnessScenarioCase(
        name=case.id,
        message=case.question,
        llm_router_payload=_build_llm_router_payload(case),
        retrieval_hits=_build_retrieval_hits(case),
        tool_results=_build_tool_results(case),
        expectations=HarnessExpectation(
            action=case.expected_action,
            intent=case.expected_intent or _expected_intent(case),
            scenario=case.expected_scenario,
            route_status=case.expected_route_status,
            route_conflict_contains=case.expected_route_conflict_contains,
            tool_names=_expected_tool_names(case),
            recovery_path=case.expected_recovery_path,
            required_citations=case.expected_citation_titles,
            answer_contains=_expected_answer_fragments(case),
            risk_level=_expected_risk_level(case),
        ),
    )


def _build_retrieval_hits(case: AfterSalesEvalCase) -> list[HarnessRetrievalHitSpec]:
    hits: list[HarnessRetrievalHitSpec] = []
    score = 0.92
    for title in case.expected_retrieval_titles:
        filename, category = _KNOWLEDGE_SOURCES[title]
        content = _read_markdown_body(AFTER_SALES_KNOWLEDGE_DIR / filename)
        hits.append(
            HarnessRetrievalHitSpec(
                title=title,
                category=category,
                content=content,
                score=score,
            )
        )
        score -= 0.08
    return hits


def _build_tool_results(case: AfterSalesEvalCase) -> list[HarnessToolResultSpec]:
    if case.id != "ASGC015":
        return []

    return [
        HarnessToolResultSpec(
            tool_name="query_after_sales_case",
            status="success",
            data={
                "case_status": "处理中",
                "latest_node": "售后单已审核通过，等待检测",
                "next_step": "检测完成后会继续更新维修结果",
            },
        )
    ]


def _expected_tool_names(case: AfterSalesEvalCase) -> list[str]:
    if case.id == "ASGC015":
        return ["query_after_sales_case"]
    return []


def _expected_risk_level(case: AfterSalesEvalCase) -> str | None:
    if case.bucket == "after_sales_complaint":
        return "high"
    return None


def _expected_answer_fragments(case: AfterSalesEvalCase) -> list[str]:
    fragments: dict[str, list[str]] = {
        "ASGC011": ["订单号", "退货", "换货", "维修", "具体问题"],
        "ASGC012": ["订单号", "问题现象"],
        "ASGC013": ["退货", "换货", "维修", "具体问题"],
        "ASGC016": ["具体问题", "故障现象"],
        "ASGC017": ["A123456", "换货", "屏幕碎了而且有明显划痕", "还不能直接创建正式售后单"],
        "ASGC014": ["人工客服继续跟进处理"],
        "ASGC019": ["人工客服继续跟进处理"],
        "ASGC015": ["最新售后进展", "等待检测"],
        "ASGC018": ["售后单号", "订单号"],
        "ASGC020": ["售后单号", "订单号"],
    }
    return fragments.get(case.id, [])


def _build_llm_router_payload(case: AfterSalesEvalCase) -> list[dict[str, object]]:
    intent = _expected_intent(case)
    if case.id in {"ASGC021", "ASGC022"}:
        return [
            {
                "intent": "unknown",
                "scenario": "unknown_qa",
                "category_hint": "after_sales",
                "confidence": 0.9,
                "reason": f"harness mock domain route for {case.id}",
            },
            {
                "intent": intent,
                "scenario": case.expected_scenario,
                "category_hint": "after_sales",
                "confidence": 0.86,
                "is_multi_intent": True,
                "reason": f"harness mock multi-intent after_sales route for {case.id}",
            },
        ]

    confidence = 0.58 if case.expected_low_confidence else 0.9
    return [
        {
            "intent": "unknown",
            "scenario": "unknown_qa",
            "category_hint": "after_sales",
            "confidence": 0.9,
            "reason": f"harness mock domain route for {case.id}",
        },
        {
            "intent": intent,
            "scenario": case.expected_scenario,
            "category_hint": "after_sales",
            "confidence": confidence,
            "reason": f"harness mock after_sales route for {case.id}",
        },
    ]


def _expected_intent(case: AfterSalesEvalCase) -> str:
    if case.expected_scenario == "policy_qa":
        return "policy"
    if case.expected_scenario in {"after_sales_apply", "after_sales_progress", "sop_qa"}:
        return "sop"
    if case.expected_scenario == "complaint_escalation":
        return "policy"
    return "unknown"


def _read_markdown_body(path: Path) -> str:
    raw_content = path.read_text(encoding="utf-8").strip()
    body_lines = raw_content.splitlines()
    if body_lines and body_lines[0].startswith("# "):
        return "\n".join(body_lines[1:]).strip()
    return raw_content
