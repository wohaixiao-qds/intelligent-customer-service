from __future__ import annotations

from app.services.skills.base import SkillDefinition

AFTER_SALES_SKILL = SkillDefinition(
    name="after_sales",
    domains=("after_sales",),
    scenarios=(
        "after_sales_apply",
        "after_sales_progress",
        "policy_qa",
        "sop_qa",
        "complaint_escalation",
    ),
    prompt_names=(
        "domain_router_llm",
        "after_sales_router_llm",
        "after_sales_decision_boundary",
        "after_sales_handoff_summary",
        "after_sales_apply_boundary_answer",
        "router_llm",
        "clarify_after_sales_apply",
        "clarify_after_sales_progress",
        "tool_after_sales_progress_answer",
        "guardrail_sensitive_after_sales",
    ),
    tool_names=(
        "query_after_sales_case",
        "create_ticket_preview",
    ),
    metadata={
        "description": "售后域 skill，承接售后申请、进度、规则流程与投诉升级。",
        "sub_scenarios": [
            "after_sales_rule",
            "after_sales_process",
            "after_sales_apply",
            "after_sales_progress",
            "after_sales_complaint",
            "after_sales_exception",
        ],
        "guardrail": {
            "risk_tags": ["sensitive_after_sales", "insufficient_knowledge"],
            "handoff_prompt": "guardrail_sensitive_after_sales",
            "high_risk_scenarios": ["complaint_escalation"],
        },
        "response_prompts": {
            "handoff_summary": "after_sales_handoff_summary",
            "apply_boundary_answer": "after_sales_apply_boundary_answer",
            "progress_tool_answer": "tool_after_sales_progress_answer",
            "clarify_apply": "clarify_after_sales_apply",
            "clarify_progress": "clarify_after_sales_progress",
        },
    },
)
