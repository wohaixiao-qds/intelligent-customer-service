"""Synthesize layer — unified LLM expression (Phase 2).

Takes the rule/template draft answer produced by ``build_response`` and
rewrites it into a natural, persona-consistent reply using conversation
history + the turn's evidence. This replaces the template wall: templates
remain as the draft / fallback, the LLM owns the final voice.

Contract:
- Feature-flagged via ``settings.agent_synthesize_llm_enabled``. Off ⇒ no-op.
- Runs as a graph node between ``response`` and ``guardrail``; only touches
  ``answer``, leaving ``draft_answer`` as the deterministic fallback.
- Fail-safe: any LLM error ⇒ keep the draft answer, never break the turn.
- Anti-hallucination: the prompt forbids adding facts beyond draft/evidence;
  citation grounding is enforced separately in Phase 4.
"""

from __future__ import annotations

from app.core.config import settings
from app.prompts import prompt_selector_from_state, render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway

_HISTORY_TURNS = 6


def synthesize(state: AgentState) -> AgentState:
    """Rewrite the draft answer into a natural reply; no-op when flag off."""
    if state.get("locked_answer"):
        # Policy-locked replies (e.g. boundary declines) must not be rewritten
        # — synthesize is an enhancement, never override a safety lock.
        return {}
    try:
        built = build_synthesize_request(state)
    except Exception:
        # Prompt rendering must not crash the turn — degrade to the draft.
        return {}
    if built is None:
        return {}
    llm_request, _draft = built
    try:
        response = get_model_gateway().generate(
            llm_request,
            # model_route currently carries a policy *tier* label (e.g.
            # "openai") rather than a registered backend, so bypass it and use
            # the configured default backend until tier→backend mapping lands.
            model_route=None,
        )
        reply = response.output_text.strip()
        if not reply:
            return {}
        return {"answer": reply}
    except Exception:
        # Synthesize is an enhancement; on any failure (network, provider,
        # parse, budget) keep the deterministic draft and never break the turn.
        return {}


def _select_persona(state: AgentState) -> str:
    """Pick a persona variant based on the understand layer's emotion/urgency.

    Frustrated/angry/urgent users get the empathetic persona; calm + low urgency
    stays on the default. High urgency (≥0.8) also routes to empathetic even when
    the emotion label is calm —兑现 understand prompt 里 urgency 影响语气 的承诺。
    Falls back to default if both signals are absent.
    """
    emotion = str(state.get("emotion") or "calm")
    try:
        urgency = float(state.get("urgency") or 0.0)
    except (TypeError, ValueError):
        urgency = 0.0
    if emotion in {"frustrated", "angry", "urgent"} or urgency >= 0.8:
        return settings.agent_persona_empathetic
    return settings.agent_persona


def build_synthesize_request(state: AgentState) -> tuple[LLMRequest, str] | None:
    """Build the synthesize LLM request + the draft it should rewrite.

    Returns ``None`` when synthesize is off or there is no draft to rewrite.
    Shared by the sync ``synthesize`` node and the streaming runtime so both
    paths rewrite identically.

    Chitchat is synthesize-FIRST: there is no fixed template to rewrite (a
    greeting template would force "谢谢" into a wrong "在的～" reply). Instead
    synthesize generates freely from the user message + persona + understand
    reason, and the greeting template in ``_conversation_reply`` is only the
    fallback when synthesize is off / fails.
    """
    if not settings.agent_synthesize_llm_enabled:
        return None

    if state.get("dialog_act") == "chitchat":
        return _build_chitchat_request(state)

    draft = str(state.get("draft_answer") or state.get("answer") or "").strip()
    if not draft:
        return None

    request = state["request"]
    message = str(state.get("normalized_query") or request.message)
    prompt = render_prompt(
        "synthesize",
        selector=prompt_selector_from_state(state),
        persona=_select_persona(state),
        recent_history=_format_history(state),
        message=message,
        evidence=_format_evidence(state),
        draft_answer=draft,
    )
    llm_request = LLMRequest(
        task="synthesize",
        messages=[
            LLMMessage(role="system", content=prompt),
            LLMMessage(role="user", content=f"/no_think\n{message}"),
        ],
        response_format="text",
        temperature=0.75,
        top_p=0.9,
        repetition_penalty=1.15,
        metadata={"component": "synthesize"},
    )
    return llm_request, draft


def _build_chitchat_request(
    state: AgentState,
) -> tuple[LLMRequest, str] | None:
    """Generate (not rewrite) a chitchat reply from message + persona + reason."""
    draft = str(state.get("draft_answer") or state.get("answer") or "").strip()
    request = state["request"]
    message = str(state.get("normalized_query") or request.message)
    prompt = render_prompt(
        "synthesize_chitchat",
        selector=prompt_selector_from_state(state),
        persona=_select_persona(state),
        recent_history=_format_history(state),
        message=message,
        understand_reason=str(state.get("understand_reason") or ""),
    )
    llm_request = LLMRequest(
        task="synthesize",
        messages=[
            LLMMessage(role="system", content=prompt),
            LLMMessage(role="user", content=f"/no_think\n{message}"),
        ],
        response_format="text",
        temperature=0.6,
        metadata={"component": "synthesize_chitchat"},
    )
    return llm_request, draft


def _format_history(state: AgentState) -> str:
    messages = list(state.get("recent_messages") or [])[-_HISTORY_TURNS:]
    if not messages:
        return "（无）"
    lines = []
    for item in messages:
        role = str(item.get("role") or "user")
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        speaker = "用户" if role == "user" else "客服"
        lines.append(f"{speaker}：{content}")
    return "\n".join(lines) if lines else "（无）"


def _format_evidence(state: AgentState) -> str:
    """Compact, trustworthy context for the rewriter (facts + retrieval/tool)."""
    blocks: list[str] = []

    facts = dict(state.get("resolved_facts") or {})
    if facts:
        fact_lines = [f"- {k}: {v}" for k, v in facts.items() if v]
        if fact_lines:
            blocks.append("已知事实：\n" + "\n".join(fact_lines))

    hits = list(state.get("retrieval_hits") or [])
    if hits:
        hit_lines = [f"- 《{h.title}》：{h.content[:200]}" for h in hits[:3]]
        blocks.append("检索知识：\n" + "\n".join(hit_lines))

    tool_results = list(state.get("tool_results") or [])
    if tool_results:
        first = tool_results[0]
        data = first.get("data") if isinstance(first, dict) else None
        if isinstance(data, dict) and data:
            blocks.append("工具结果：" + str(data)[:400])

    dialog_act = state.get("dialog_act")
    if dialog_act:
        blocks.append(f"对话动作：{dialog_act}")

    return "\n\n".join(blocks) if blocks else "（无）"
