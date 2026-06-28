from __future__ import annotations

from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.policies.rules import AGENT_POLICY_VERSION
from app.core.config import settings
from app.prompts import get_prompt_trace, reset_prompt_trace
from app.prompts.registry import DEFAULT_PROMPT_VERSION
from app.schemas.chat import ChatResponsePayload, TraceSummary
from app.services.agents.answer_check import check_answer_alignment
from app.services.agents.continuity import build_task_card
from app.services.agents.context_builder import build_context
from app.services.agents.decision import make_decision
from app.services.agents.evidence import judge_evidence
from app.services.agents.grounding import apply_grounding
from app.services.agents.guardrail import apply_guardrail
from app.services.agents.input_guard import apply_input_guard
from app.services.agents.route_check import check_route
from app.services.agents.response import build_response
from app.services.agents.retrieval import retrieve_knowledge
from app.services.agents.router import route_query
from app.services.agents.skill_router import assign_skill
from app.services.agents.state import (
    AgentState,
    PersistedConversationState,
    WorkflowRunResult,
    WorkflowTraceNode,
)
from app.services.agents.synthesize import synthesize
from app.services.agents.synthesize import build_synthesize_request
from app.services.agents.tool_executor import run_tools
from app.services.agents.tool_planner import plan_tools
from app.services.agents.understand import understand
from app.services.confidence import classify_confidence
from app.services.llm import (
    LLMCallRecord,
    get_model_gateway,
    llm_call_recorder,
    recorder_armed,
    write_cassette,
)


def run_agent_runtime(
    db: Session,
    tenant_id: UUID,
    request,
    *,
    persisted_state: PersistedConversationState | None = None,
) -> WorkflowRunResult:
    reset_prompt_trace()
    compiled = _build_compiled_graph(db, tenant_id, through_response_only=False)
    trace_nodes: list[WorkflowTraceNode] = []
    with llm_call_recorder() as llm_calls:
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

        while True:
            started_at = perf_counter()
            try:
                update = next(iterator)
            except StopIteration:
                break

            duration_ms = int((perf_counter() - started_at) * 1000)
            node_name, node_output = next(iter(update.items()))
            node_output = dict(node_output) if isinstance(node_output, dict) else {}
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

    llm_call_dicts = [record.to_dict() for record in llm_calls]
    if llm_call_dicts:
        write_cassette(
            llm_calls,
            session_id=request.session_id,
            turn_index=0,
        )

    hit_count = _resolve_retrieval_hit_count(state)
    prompt_versions = _resolve_prompt_versions(state)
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
        selected_skill=state.get("selected_skill"),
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
        llm_calls=llm_call_dicts,
    )


def _build_compiled_graph(
    db: Session,
    tenant_id: UUID,
    *,
    through_response_only: bool,
):
    """Build the agent graph.

    ``through_response_only=True`` stops at ``response`` (response→END), used by
    the streaming runtime which streams synthesize tokens and applies guardrail
    outside the graph so the final answer can flow token-by-token to the client.
    """
    graph = StateGraph(AgentState)
    graph.add_node("context", build_context)
    graph.add_node("input_guard", apply_input_guard)
    graph.add_node("understand", understand)
    graph.add_node("router", route_query)
    graph.add_node("skill_router", assign_skill)
    graph.add_node("route_check", check_route)
    graph.add_node("decision", make_decision)
    graph.add_node("tool_planner", plan_tools)
    graph.add_node("tool_executor", run_tools)
    graph.add_node("retrieval", lambda state: retrieve_knowledge(db, tenant_id, state))
    graph.add_node("evidence", judge_evidence)
    graph.add_node("answer_check", check_answer_alignment)
    graph.add_node("response", build_response)
    if not through_response_only:
        graph.add_node("synthesize", synthesize)
        graph.add_node("grounding", apply_grounding)
        graph.add_node("guardrail", apply_guardrail)

    graph.add_edge(START, "context")
    # Phase 4 input-side guardrail: fast-path escalation/safety inputs straight
    # to response (handoff), skipping the understand LLM call entirely.
    graph.add_edge("context", "input_guard")
    graph.add_conditional_edges(
        "input_guard",
        _route_after_input_guard,
        {"forced": "response", "normal": "understand"},
    )
    graph.add_conditional_edges(
        "understand",
        _route_after_understand,
        {"conversation": "response", "business": "router"},
    )
    graph.add_edge("router", "skill_router")
    graph.add_edge("skill_router", "route_check")
    graph.add_edge("route_check", "decision")
    graph.add_conditional_edges(
        "decision",
        _route_after_decision,
        {"tool_planner": "tool_planner", "retrieval": "retrieval", "response": "response"},
    )
    graph.add_edge("tool_planner", "tool_executor")
    graph.add_edge("tool_executor", "decision")
    graph.add_edge("retrieval", "evidence")
    graph.add_edge("evidence", "answer_check")
    graph.add_edge("answer_check", "response")
    if through_response_only:
        graph.add_edge("response", END)
    else:
        graph.add_edge("response", "synthesize")
        graph.add_edge("synthesize", "grounding")
        graph.add_edge("grounding", "guardrail")
        graph.add_edge("guardrail", END)
    return graph.compile()


def stream_agent_runtime(
    db: Session,
    tenant_id: UUID,
    request,
    *,
    persisted_state: PersistedConversationState | None = None,
):
    """Yield SSE-ready events for one agent turn.

    Event shapes:
      {"type": "node", "name", "duration_ms"}
      {"type": "answer_start"}
      {"type": "answer_delta", "text"}   (real LLM tokens when synthesize is on)
      {"type": "done", "result": WorkflowRunResult}
    Falls back to the draft answer (single delta) when synthesize is off or fails.
    """
    reset_prompt_trace()
    compiled = _build_compiled_graph(db, tenant_id, through_response_only=True)
    trace_nodes: list[WorkflowTraceNode] = []
    llm_calls: list[LLMCallRecord] = []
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
    while True:
        started_at = perf_counter()
        # Bracket each graph step so the recorder ContextVar is set and reset
        # inside the same context (no ``yield`` between them). The SSE stream
        # is driven across context copies by FastAPI's threadpool, so a single
        # spanning ``with llm_call_recorder()`` would trip ``ValueError: ...
        # was created in a different Context`` on reset.
        try:
            with recorder_armed(llm_calls):
                update = next(iterator)
        except StopIteration:
            break
        duration_ms = int((perf_counter() - started_at) * 1000)
        node_name, node_output = next(iter(update.items()))
        node_output = dict(node_output) if isinstance(node_output, dict) else {}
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
        yield {"type": "node", "name": node_name, "duration_ms": duration_ms}

    yield {"type": "answer_start"}
    synthesize_started = perf_counter()
    streamed_parts: list[str] = []
    stream_failed = False
    locked = bool(state.get("locked_answer"))
    try:
        built = None if locked else build_synthesize_request(state)
    except Exception:
        built = None
    if built is not None:
        llm_request, _draft = built
        stream_iter = get_model_gateway().generate_stream(
            llm_request, model_route=None
        )
        try:
            while True:
                # Re-arm per chunk for the same cross-context reason as above.
                with recorder_armed(llm_calls):
                    chunk = next(stream_iter, None)
                if chunk is None:
                    break
                if not chunk:
                    continue
                streamed_parts.append(chunk)
                yield {"type": "answer_delta", "text": chunk}
        except Exception:
            # Mid-stream failure: discard the partial — the client will be
            # told to replace its buffer with the draft below.
            stream_failed = True

    streamed = "".join(streamed_parts).strip()
    draft = str(state.get("draft_answer") or state.get("answer") or "")
    if stream_failed or not streamed:
        # If we already pushed tokens, instruct the client to replace its
        # buffer; otherwise emit the draft as a normal delta.
        event_type = "answer_replace" if streamed_parts else "answer_delta"
        yield {"type": event_type, "text": draft}
        answer = draft
    else:
        answer = streamed
    # Synthesize ran outside the graph (streamed token-by-token); mirror it
    # into trace_nodes so streaming and sync traces have the same shape.
    trace_nodes.append(
        WorkflowTraceNode(
            node_name="synthesize",
            input_summary=_summarize_state_for_trace("synthesize", state),
            output_summary=_summarize_output_for_trace({"answer": answer}),
            status="success",
            duration_ms=int((perf_counter() - synthesize_started) * 1000),
        )
    )

    # grounding + guardrail run after the answer is final (same ordering as sync).
    state["answer"] = answer
    state["draft_answer"] = state.get("draft_answer") or answer

    # Grounding check: if the synthesize rewrite introduced specifics not in
    # evidence, revert to the draft and tell the client to replace its buffer.
    grounding_started = perf_counter()
    pre_grounding = answer
    try:
        grounding_update = apply_grounding(state)
        if not isinstance(grounding_update, dict):
            grounding_update = {}
    except Exception:
        # Grounding is a guard, never a crash — fail open (no revert).
        grounding_update = {}
    if grounding_update:
        state.update(grounding_update)
        answer = str(state.get("answer", answer))
    trace_nodes.append(
        WorkflowTraceNode(
            node_name="grounding",
            input_summary=_summarize_state_for_trace("grounding", state),
            output_summary=_summarize_output_for_trace(
                grounding_update if isinstance(grounding_update, dict) else {}
            ),
            status="success",
            duration_ms=int((perf_counter() - grounding_started) * 1000),
        )
    )
    if answer != pre_grounding:
        yield {"type": "answer_replace", "text": answer}

    guardrail_started = perf_counter()
    pre_guardrail = answer
    state["answer"] = answer
    guardrail_update = apply_guardrail(state)
    if isinstance(guardrail_update, dict):
        state.update(guardrail_update)
        answer = str(state.get("answer", answer))
    trace_nodes.append(
        WorkflowTraceNode(
            node_name="guardrail",
            input_summary=_summarize_state_for_trace("guardrail", state),
            output_summary=_summarize_output_for_trace(
                guardrail_update if isinstance(guardrail_update, dict) else {}
            ),
            status="success",
            duration_ms=int((perf_counter() - guardrail_started) * 1000),
        )
    )
    # If guardrail overrode the text the client already saw (e.g. forced
    # handoff), instruct the client to replace its buffer so the streamed
    # tokens match the persisted final reply.
    if answer != pre_guardrail:
        yield {"type": "answer_replace", "text": answer}

    llm_call_dicts = [record.to_dict() for record in llm_calls]
    if llm_call_dicts:
        write_cassette(llm_calls, session_id=request.session_id, turn_index=0)

    hit_count = _resolve_retrieval_hit_count(state)
    prompt_versions = _resolve_prompt_versions(state)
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
    result = WorkflowRunResult(
        response=response,
        response_log_id=None,
        selected_skill=state.get("selected_skill"),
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
        llm_calls=llm_call_dicts,
    )
    yield {"type": "done", "result": result}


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
            "route_source": state.get("route_source"),
            "route_stage": state.get("route_stage"),
            "recovery_reason": state.get("recovery_reason"),
            "router_policy": dict(state.get("router_policy") or {}),
            "recovery_path": list(state.get("recovery_path") or []),
            "risk_level": state.get("risk_level"),
            "input_risk_level": state.get("input_risk_level"),
            "input_risk_tags": list(state.get("input_risk_tags") or []),
            "emotion": state.get("emotion"),
            "urgency": state.get("urgency"),
            "confidence_level": state.get("confidence_level"),
            "tool_status": state.get("tool_status"),
            "evidence_status": state.get("evidence_status"),
            "route_status": state.get("route_status"),
            "route_conflict_reason": state.get("route_conflict_reason"),
            "answer_alignment": state.get("answer_alignment"),
            "answer_conflict_reason": state.get("answer_conflict_reason"),
            "model_route": dict(state.get("model_route") or {}),
            "selected_skill": state.get("selected_skill"),
            "skill_metadata": dict(state.get("skill_metadata") or {}),
            "task_card": build_task_card(
                scenario=str(state.get("scenario") or "unknown_qa"),
                category_hint=(
                    str(state.get("category_hint"))
                    if state.get("category_hint") is not None
                    else None
                ),
                resolved_facts=dict(state.get("resolved_facts") or {}),
                missing_slots=list(state.get("missing_slots") or []),
                continuity_mode=str(state.get("continuity_mode") or "new_task"),
                existing=dict(state.get("task_card") or {}),
            ),
            "continuity_mode": state.get("continuity_mode"),
            "memory_recall_target": state.get("memory_recall_target"),
            "policy_version": AGENT_POLICY_VERSION,
            "prompt_version": _prompt_version_label(_resolve_prompt_versions(state)),
            "prompt_versions": _resolve_prompt_versions(state),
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
    if node_name == "input_guard":
        return {
            "message": str(state.get("normalized_query") or request.message),
            "forced": state.get("next_action") == "handoff",
            "risk_tags": list(state.get("input_risk_tags") or []),
        }
    if node_name == "synthesize":
        return {
            "emotion": state.get("emotion"),
            "urgency": state.get("urgency"),
            "locked": state.get("locked_answer"),
        }
    if node_name == "router":
        return {
            "normalized_query": state.get("normalized_query", request.message),
            "conversation_stage": state.get("conversation_stage"),
            "persisted_scenario": (state.get("persisted_state") or {}).get("scenario"),
            "continuity_mode": state.get("continuity_mode"),
        }
    if node_name == "skill_router":
        return {
            "scenario": state.get("scenario"),
            "category_hint": state.get("category_hint"),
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
        if key == "skill_metadata" and isinstance(value, dict):
            summary[key] = {
                "domains": value.get("domains", []),
                "scenarios": value.get("scenarios", []),
            }
            continue
        if key == "router_policy" and isinstance(value, dict):
            summary[key] = {
                "domain": value.get("domain"),
                "llm_primary": value.get("llm_primary"),
                "allowed_scenarios": value.get("allowed_scenarios", []),
                "clarify_confidence_threshold": value.get("clarify_confidence_threshold"),
                "high_risk_scenarios": value.get("high_risk_scenarios", []),
            }
            continue
        if key == "task_card" and isinstance(value, dict):
            summary[key] = {
                "domain": value.get("domain"),
                "scenario": value.get("scenario"),
                "status": value.get("status"),
                "missing_slots": value.get("missing_slots", []),
            }
            continue
        if key == "recovery_path" and isinstance(value, list):
            summary[key] = list(value)
            continue
        summary[key] = value

    return summary


def _route_after_input_guard(state: AgentState) -> str:
    """Phase 4: forced handoff from the input guard skips understand."""
    if state.get("next_action") == "handoff" and state.get("input_risk_tags"):
        return "forced"
    return "normal"


def _route_after_understand(state: AgentState) -> str:
    """Route based on the understand layer's dialog_act.

    Conversation acts (identity/boundary/chitchat/clarify) short-circuit to a
    direct response. These are reply-only with no side effects, AND the model's
    self-rated confidence is a garbage signal for them — it conflates "no
    business intent" with "uncertain classification" (e.g. "你好" → chitchat @
    confidence 0.0). So we trust the act classification itself and do NOT gate
    it by confidence. execute/recall/unknown fall through to the deterministic
    business chain, where high-stakes validation (tool args, decision) lives.

    Falls back to business when the flag is off or no act was produced.
    """
    if not settings.agent_understand_llm_enabled:
        return "business"
    if state.get("dialog_act") in {"identity", "boundary", "chitchat", "clarify"}:
        return "conversation"
    return "business"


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


def _resolve_prompt_versions(state: AgentState) -> dict[str, str]:
    prompt_versions = dict(get_prompt_trace())
    prompt_versions.update(dict(state.get("prompt_versions") or {}))
    return prompt_versions
