"""Input-side guardrail (Phase 4) — the input half of dual guardrail.

Runs right after ``context`` and before ``understand``. Structurally fast-paths
inputs that should go straight to human handoff — complaint escalation, legal
threats, regulatory mentions — so the LLM understand call is skipped (cost +
latency) and an angry user never gets a tone-deaf bot reply first.

Contract:
- Deterministic keyword rules (no LLM). Output-side ``apply_guardrail`` still
  runs last for content checks; this node is the early fast-path.
- On a hit: sets ``next_action="handoff"``, ``response_mode="direct_response"``,
  locks the answer (synthesize must not rewrite the handoff template), tags the
  risk, and provides a handoff reason. Routing then skips ``understand``.
- On a miss: returns ``{}`` (no-op), the normal pipeline runs unchanged.
"""

from __future__ import annotations

from app.services.agents.state import AgentState

# Hard escalation signals — the user is going around the bot (regulator, court,
# press) or explicitly threatening action. Always hand off, never engage.
# Note: standalone "投诉" is intentionally excluded — it's common venting the
# bot should de-escalate; only unambiguous go-around signals fast-path here.
# "工商局"/"工商投诉" instead of bare "工商" to avoid matching "工商银行".
_ESCALATION_KEYWORDS = (
    "工商局",
    "工商投诉",
    "12315",
    "黑猫",
    "法院",
    "起诉",
    "立案",
    "律师函",
    "曝光",
    "媒体曝光",
    "消协",
    "消费者协会",
    "维权",
)

# Threatening self-harm / safety language → immediate handoff to a human.
_SAFETY_KEYWORDS = ("不活了", "不想活", "自杀", "跳楼", "报警")


def apply_input_guard(state: AgentState) -> AgentState:
    message = str(
        state.get("normalized_query") or state["request"].message
    )
    risk_tags: list[str] = []
    reason = ""

    if any(keyword in message for keyword in _SAFETY_KEYWORDS):
        risk_tags.append("safety_self_harm")
        reason = "用户消息含安全风险信号，立即转人工。"
    elif any(keyword in message for keyword in _ESCALATION_KEYWORDS):
        risk_tags.append("complaint_escalation")
        reason = "用户消息含投诉/法务/监管升级信号，直接转人工避免激化。"

    if not risk_tags:
        return {}

    return {
        "intent": "unknown",
        "scenario": "complaint_escalation",
        "next_action": "handoff",
        "response_mode": "direct_response",
        "input_risk_level": "high",
        "input_risk_tags": risk_tags,
        # Lock the handoff reply so synthesize can't soften/rewrite it.
        "locked_answer": True,
        "decision_reason": reason,
        "handoff_reason": reason,
    }
