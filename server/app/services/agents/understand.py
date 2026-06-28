"""Understand layer — LLM-driven conversational understanding.

Phase 1 of the harness-first + LLM architecture. Replaces keyword-based
intent / continuity / boundary detection with a single LLM call that takes
the recent history + persisted facts + current message and returns a fixed
structured schema.

Design contract:
- Feature-flagged via ``settings.agent_understand_llm_enabled``. When off
  (the default) this node is a no-op and the existing rule chain is the
  sole source of truth — zero behaviour change, existing tests unaffected.
- Fail-safe: any LLM / parse error returns an empty update so the rule
  chain continues to own the turn. The recorder captures the failed call.
- Regex-injected facts (already in ``resolved_facts`` from ``build_context``)
  override LLM-extracted facts — deterministic sources win over stochastic
  ones (see architecture doc §8).
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from app.core.config import settings
from app.prompts import prompt_selector_from_state, render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway

DialogAct = Literal[
    "execute",
    "clarify",
    "recall",
    "identity",
    "boundary",
    "chitchat",
    "unknown",
]

_VALID_DIALOG_ACTS: frozenset[str] = frozenset(
    {"execute", "clarify", "recall", "identity", "boundary", "chitchat"}
)
_VALID_EMOTIONS: frozenset[str] = frozenset(
    {"calm", "frustrated", "angry", "urgent"}
)
_VALID_CONTINUE_STRENGTHS: frozenset[str] = frozenset({"hard", "soft", "none"})
_HISTORY_TURNS = 6


def understand(state: AgentState) -> AgentState:
    """LLM understand node. No-op unless the feature flag is enabled."""
    if not settings.agent_understand_llm_enabled:
        return {}

    request = state["request"]
    message = str(state.get("normalized_query") or request.message)

    try:
        prompt = render_prompt(
            "understand",
            selector=prompt_selector_from_state(state),
            recent_history=_format_history(state),
            known_facts=_format_facts(state.get("resolved_facts")),
            missing_slots=_format_missing_slots(state.get("missing_slots")),
            message=message,
        )
        response = get_model_gateway().generate(
            LLMRequest(
                task="understand",
                messages=[
                    LLMMessage(role="system", content=prompt),
                    LLMMessage(role="user", content=message),
                ],
                response_format="json",
                temperature=0.0,
                metadata={"component": "understand"},
            ),
            # See synthesize.py: tier-route provider label isn't a registered
            # backend yet, so use the configured default backend.
            model_route=None,
        )
        parsed = _parse_payload(response.output_text)
        if parsed is None:
            return {}
        return _build_state_update(parsed, state)
    except Exception:
        # Understand is an enhancement; any failure (prompt render, network,
        # provider, parse, budget, state-merge) degrades gracefully to the rule chain.
        return {}


def _build_state_update(parsed: dict[str, Any], state: AgentState) -> AgentState:
    """Merge LLM output with deterministic facts; deterministic wins."""
    dialog_act = parsed["dialog_act"]
    confidence = parsed["confidence"]
    llm_facts = dict(parsed.get("facts") or {})
    resolved_facts = dict(state.get("resolved_facts") or {})

    # Deterministic regex-injected facts override stochastic LLM ones.
    merged_facts: dict[str, object] = {}
    for key, value in llm_facts.items():
        if value in (None, ""):
            continue
        merged_facts[str(key)] = value
    for key, value in resolved_facts.items():
        if value in (None, ""):
            continue
        merged_facts[str(key)] = value  # deterministic override

    update: dict[str, object] = {
        "dialog_act": dialog_act,
        "understand_intent": parsed.get("intent") or "unknown",
        "understand_confidence": confidence,
        "understand_reason": parsed.get("reason") or "",
        "understand_facts": merged_facts,
        "ready_to_execute": bool(parsed.get("ready_to_execute")),
        "continue_strength": parsed.get("continue_strength") or "none",
        "emotion": parsed.get("emotion") or "calm",
        "urgency": parsed.get("urgency", 0.0),
    }
    one_question = str(parsed.get("one_question") or "").strip()
    if one_question:
        update["one_question"] = one_question
    return update  # type: ignore[return-value]


def _extract_json_object(output_text: str) -> Any:
    """Robustly extract the first JSON object from a small-model response.

    Handles two failure modes common with local models (qwen3-4b etc.):
    - ``<think>...</think>`` reasoning blocks preceding the answer.
    - Prose wrapped around the JSON object.
    Returns the parsed object, or ``None`` if no valid JSON is found.
    """
    if not output_text:
        return None
    # Drop reasoning blocks entirely.
    cleaned = re.sub(r"<think>.*?</think>", " ", output_text, flags=re.DOTALL)
    # Fast path: the whole thing is already JSON.
    try:
        return json.loads(cleaned.strip())
    except (ValueError, TypeError):
        pass
    # Fallback: pull out the first balanced {...} region.
    start = cleaned.find("{")
    while start != -1:
        depth = 0
        for index in range(start, len(cleaned)):
            char = cleaned[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(cleaned[start : index + 1])
                    except (ValueError, TypeError):
                        break
        start = cleaned.find("{", start + 1)
    return None


def _parse_payload(output_text: str) -> dict[str, Any] | None:
    payload = _extract_json_object(output_text)
    if payload is None:
        return None
    if not isinstance(payload, dict):
        return None

    dialog_act = str(payload.get("dialog_act") or "").strip()
    if dialog_act not in _VALID_DIALOG_ACTS:
        return None

    continue_strength = str(payload.get("continue_strength") or "none")
    if continue_strength not in _VALID_CONTINUE_STRENGTHS:
        continue_strength = "none"

    try:
        confidence = float(payload.get("confidence") or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    emotion = str(payload.get("emotion") or "calm")
    if emotion not in _VALID_EMOTIONS:
        emotion = "calm"

    try:
        urgency = float(payload.get("urgency") or 0.0)
    except (TypeError, ValueError):
        urgency = 0.0
    urgency = max(0.0, min(1.0, urgency))

    facts = payload.get("facts")
    if not isinstance(facts, dict):
        facts = {}

    return {
        "dialog_act": dialog_act,
        "intent": str(payload.get("intent") or "unknown"),
        "emotion": emotion,
        "urgency": urgency,
        "facts": {str(k): v for k, v in facts.items()},
        "ready_to_execute": bool(payload.get("ready_to_execute")),
        "one_question": str(payload.get("one_question") or ""),
        "continue_strength": continue_strength,
        "confidence": confidence,
        "reason": str(payload.get("reason") or ""),
    }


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


def _format_facts(resolved_facts: object) -> str:
    facts = dict(resolved_facts or {})  # type: ignore[arg-type]
    if not facts:
        return "（无）"
    return "\n".join(f"- {key}: {value}" for key, value in facts.items() if value)


def _format_missing_slots(missing_slots: object) -> str:
    slots = list(missing_slots or [])  # type: ignore[arg-type]
    return "、".join(str(slot) for slot in slots) if slots else "（无）"
