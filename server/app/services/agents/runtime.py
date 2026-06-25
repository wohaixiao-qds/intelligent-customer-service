from __future__ import annotations

from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.policies.rules import AGENT_POLICY_VERSION
from app.prompts import get_prompt_trace, reset_prompt_trace
from app.prompts.registry import DEFAULT_PROMPT_VERSION
from app.schemas.chat import ChatResponsePayload, TraceSummary
from app.services.agents.answer_check import check_answer_alignment
from app.services.agents.context_builder import build_context
from app.services.agents.decision import make_decision
from app.services.agents.evidence import judge_evidence
from app.services.agents.guardrail import apply_guardrail
from app.services.agents.route_check import check_route
from app.services.agents.response import build_response
from app.services.agents.retrieval import retrieve_knowledge
from app.services.agents.router import route_query
from app.services.agents.state import (
    AgentState,
    PersistedConversationState,
    WorkflowRunResult,
    WorkflowTraceNode,
)
from app.services.agents.tool_executor import run_tools
from app.services.agents.tool_planner import plan_tools
from app.services.confidence import classify_confidence


def run_agent_runtime(
    db: Session,
    tenant_id: UUID,
    request,
    *,
    persisted_state: PersistedConversationState | None = None,
) -> WorkflowRunResult:
    reset_prompt_trace()
    graph = StateGraph(AgentState)
    graph.add_node("context", build_context)
    graph.add_node("router", route_query)
    graph.add_node("route_check", check_route)
    graph.add_node("decision", make_decision)
    graph.add_node("tool_planner", plan_tools)
    graph.add_node("tool_executor", run_tools)
    graph.add_node("retrieval", lambda state: retrieve_knowledge(db, tenant_id, state))
    graph.add_node("evidence", judge_evidence)
    graph.add_node("answer_check", check_answer_alignment)
    graph.add_node("response", build_response)
    graph.add_node("guardrail", apply_guardrail)

    graph.add_edge(START, "context")
    graph.add_edge("context", "router")
    graph.add_edge("router", "route_check")
    graph.add_edge("route_check", "decision")
    graph.add_conditional_edges(
        "decision",
        _route_after_decision,
        {
            "tool_planner": "tool_planner",
            "retrieval": "retrieval",
            "response": "response",
        },
    )
    graph.add_edge("tool_planner", "tool_executor")
    graph.add_edge("tool_executor", "decision")
    graph.add_edge("retrieval", "evidence")
    graph.add_edge("evidence", "answer_check")
    graph.add_edge("answer_check", "response")
    graph.add_edge("response", "guardrail")
    graph.add_edge("guardrail", END)

    compiled = graph.compile()
    iterator = compiled.stream(
        {
            "request": request,
            "tenant_id": tenant_id,
            "persisted_state": persisted_state or {},
            "loop_count": 0,
        },
        stream_mode="updates",
    )
    state: AgentState = {
        "request": request,
        "tenant_id": tenant_id,
        "persisted_state": persisted_state or {},
        "loop_count": 0,
    }
    trace_nodes: list[WorkflowTraceNode] = []

    while True:
        started_at = perf_counter()
        try:
            update = next(iterator)
        except StopIteration:
            break

        duration_ms = int((perf_counter() - started_at) * 1000)
        node_name, node_output = next(iter(update.items()))
        node_output = dict(node_output)
        trace_nodes.append(
            WorkflowTraceNode(
                node_name=node_name,
                input_summary=_summarize_state_for_trace(node_name, state),
                output_summary=_summarize_output_for_trace(node_output),
                status="success",
                duration_ms=duration_ms,
            )
        )
        state.update(node_output)

    hit_count = _resolve_retrieval_hit_count(state)
    prompt_versions = get_prompt_trace()
    response = ChatResponsePayload(
        session_id=request.session_id,
        answer=state["answer"],
        confidence=round(state["confidence"], 4),
        action=state["action"],
        citations=state.get("citations", []),
        trace_summary=TraceSummary(
            intent=state["intent"],
            retrieval_confidence=round(state.get("retrieval_confidence", 0.0), 4),
            confidence_level=state.get(
                "confidence_level",
                classify_confidence(float(state.get("confidence", 0.0))),
            ),
            hit_count=hit_count,
            has_conflict=_resolve_retrieval_has_conflict(state),
            risk_level=state.get("risk_level", "low"),
        ),
        handoff_reason=state.get("handoff_reason"),
        handoff_payload=state.get("handoff_payload"),
        created_at=datetime.now(UTC),
    )
    return WorkflowRunResult(
        response=response,
        response_log_id=None,
        intent=state["intent"],
        scenario=state.get("scenario"),
        category_hint=state.get("category_hint"),
        retrieval_hits=state.get("retrieval_hits", []),
        retrieval_trace=state.get("retrieval_trace", {}),
        retrieval_confidence=state.get("retrieval_confidence", 0.0),
        confidence_level=state.get("confidence_level", "low"),
        tool_calls=state.get("tool_calls", []),
        tool_results=state.get("tool_results", []),
        tool_status=state.get("tool_status"),
        evidence_status=state.get("evidence_status"),
        decision_reason=state.get("decision_reason"),
        prompt_versions=prompt_versions,
        model_route=state.get("model_route"),
        risk_level=state.get("risk_level", "low"),
        risk_tags=state.get("risk_tags", []),
        trace_nodes=trace_nodes,
        draft_answer=state.get("draft_answer", state["answer"]),
        handoff_reason=state.get("handoff_reason"),
        handoff_payload=state.get("handoff_payload"),
        state_snapshot=_build_state_snapshot(state),
    )


def _resolve_retrieval_hit_count(state: AgentState) -> int:
    fallback = len(state.get("retrieval_hits", []))
    retrieval_trace = state.get("retrieval_trace")

    if isinstance(retrieval_trace, dict):
        return int(retrieval_trace.get("hit_count", fallback))

    if retrieval_trace is not None:
        return int(getattr(retrieval_trace, "hit_count", fallback))

    return fallback


def _resolve_retrieval_has_conflict(state: AgentState) -> bool:
    retrieval_trace = state.get("retrieval_trace")

    if isinstance(retrieval_trace, dict):
        return bool(retrieval_trace.get("has_conflict", False))

    if retrieval_trace is not None:
        return bool(getattr(retrieval_trace, "has_conflict", False))

    return False


def _build_state_snapshot(state: AgentState) -> PersistedConversationState:
    action = state.get("action")
    if action == "handoff":
        conversation_stage = "handoff"
    elif action == "clarify":
        conversation_stage = "clarifying"
    else:
        conversation_stage = "resolving"

    return {
        "conversation_stage": conversation_stage,
        "intent": state.get("intent"),
        "scenario": state.get("scenario"),
        "resolved_facts": dict(state.get("resolved_facts") or {}),
        "slots": dict(state.get("slots") or {}),
        "missing_slots": list(state.get("missing_slots") or []),
        "last_decision": state.get("action"),
        "last_tool_results": list(state.get("tool_results") or []),
        "extra_metadata": {
            "intent_confidence": state.get("intent_confidence"),
            "decision_reason": state.get("decision_reason"),
            "risk_level": state.get("risk_level"),
            "confidence_level": state.get("confidence_level"),
            "tool_status": state.get("tool_status"),
            "evidence_status": state.get("evidence_status"),
            "route_status": state.get("route_status"),
            "route_conflict_reason": state.get("route_conflict_reason"),
            "answer_alignment": state.get("answer_alignment"),
            "answer_conflict_reason": state.get("answer_conflict_reason"),
            "model_route": dict(state.get("model_route") or {}),
            "policy_version": AGENT_POLICY_VERSION,
            "prompt_version": _prompt_version_label(get_prompt_trace()),
            "prompt_versions": get_prompt_trace(),
            "handoff_reason": state.get("handoff_reason"),
            "handoff_payload": (
                state["handoff_payload"].model_dump()
                if hasattr(state.get("handoff_payload"), "model_dump")
                else state.get("handoff_payload")
            ),
        },
    }


def _summarize_state_for_trace(node_name: str, state: AgentState) -> dict[str, object]:
    request = state["request"]
    if node_name == "context":
        return {
            "message": request.message,
            "recent_messages": len(request.context.recent_messages),
            "persisted_intent": (state.get("persisted_state") or {}).get("intent"),
        }
    if node_name == "router":
        return {
            "normalized_query": state.get("normalized_query", request.message),
            "conversation_stage": state.get("conversation_stage"),
        }
    if node_name == "route_check":
        return {
            "scenario": state.get("scenario"),
            "route_status": state.get("route_status", "valid"),
        }
    if node_name == "decision":
        return {
            "scenario": state.get("scenario"),
            "tool_status": state.get("tool_status", "not_needed"),
            "loop_count": state.get("loop_count", 0),
        }
    if node_name == "tool_planner":
        return {
            "scenario": state.get("scenario"),
            "resolved_facts": state.get("resolved_facts", {}),
        }
    if node_name == "tool_executor":
        return {"tool_calls": len(state.get("tool_calls", []))}
    if node_name == "retrieval":
        return {
            "query": state.get("normalized_query", request.message),
            "intent": state.get("intent"),
            "category_hint": state.get("category_hint"),
        }
    if node_name == "evidence":
        return {
            "retrieval_hits": len(state.get("retrieval_hits", [])),
            "retrieval_confidence": state.get("retrieval_confidence", 0.0),
        }
    if node_name == "answer_check":
        return {
            "scenario": state.get("scenario"),
            "retrieval_hits": len(state.get("retrieval_hits", [])),
        }
    if node_name == "response":
        return {"retrieval_hits": len(state.get("retrieval_hits", []))}
    if node_name == "guardrail":
        return {
            "answer": state.get("answer", ""),
            "confidence": state.get("confidence", 0.0),
        }
    return {}


def _summarize_output_for_trace(output: dict[str, object]) -> dict[str, object]:
    summary: dict[str, object] = {}

    for key, value in output.items():
        if hasattr(value, "model_dump"):
            summary[key] = value.model_dump()
            continue
        if key == "retrieval_hits" and isinstance(value, list):
            summary[key] = [
                {
                    "title": hit.title,
                    "score": round(hit.score, 4),
                    "category": hit.category,
                }
                for hit in value[:3]
            ]
            continue
        if key == "retrieval_trace" and hasattr(value, "model_dump"):
            trace = value.model_dump()
            summary[key] = {
                "mode": trace.get("mode"),
                "hit_count": trace.get("hit_count"),
                "recall_summary": trace.get("recall_summary", {}),
                "rerank_summary": trace.get("rerank_summary", {}),
            }
            continue
        if key == "retrieval_trace" and isinstance(value, dict):
            summary[key] = {
                "mode": value.get("mode"),
                "hit_count": value.get("hit_count"),
                "recall_summary": value.get("recall_summary", {}),
                "rerank_summary": value.get("rerank_summary", {}),
            }
            continue
        if key == "citations" and isinstance(value, list):
            summary[key] = [citation.title for citation in value]
            continue
        if key == "recent_messages" and isinstance(value, list):
            summary[key] = len(value)
            continue
        if key == "tool_calls" and isinstance(value, list):
            summary[key] = [tool_call.get("tool_name") for tool_call in value]
            continue
        if key == "tool_results" and isinstance(value, list):
            summary[key] = [
                {
                    "tool_name": result.get("tool_name"),
                    "status": result.get("status"),
                }
                for result in value
            ]
            continue
        summary[key] = value

    return summary


def _route_after_decision(state: AgentState) -> str:
    next_action = state.get("next_action")
    response_mode = state.get("response_mode")
    if next_action == "tool":
        return "tool_planner"
    if response_mode == "retrieval":
        return "retrieval"
    return "response"


def _prompt_version_label(prompt_versions: dict[str, str]) -> str:
    if not prompt_versions:
        return DEFAULT_PROMPT_VERSION
    versions = sorted(set(prompt_versions.values()))
    if len(versions) == 1:
        return versions[0]
    return "mixed"
