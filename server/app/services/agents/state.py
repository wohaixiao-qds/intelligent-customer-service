from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, TypedDict
from uuid import UUID

from app.schemas.chat import ChatRequest, ChatResponsePayload, CitationItem
from app.schemas.retrieval import RetrievalHit, RetrievalTrace
from app.schemas.ticket import HandoffPayload
from app.services.confidence import ConfidenceLevel

ActionType = Literal["reply", "clarify", "handoff"]
DecisionActionType = Literal["reply", "clarify", "tool", "handoff"]
IntentType = Literal["product", "policy", "campaign", "sop", "transaction", "unknown"]
ConversationStage = Literal["new", "clarifying", "resolving", "handoff"]
ResponseMode = Literal["retrieval", "direct_response", "tool"]
ContinuityMode = Literal["new_task", "task_continue", "memory_recall"]
ToolStatus = Literal[
    "not_needed",
    "planned",
    "success",
    "empty",
    "failed",
    "tool_timeout",
    "tool_failed",
]
EvidenceStatus = Literal["sufficient", "insufficient", "not_applicable"]
RouteStatus = Literal["valid", "ambiguous", "inconsistent"]
AnswerAlignment = Literal["aligned", "weak", "off_topic", "not_applicable"]


class PersistedConversationState(TypedDict, total=False):
    conversation_stage: str
    intent: str | None
    scenario: str | None
    resolved_facts: dict[str, object]
    slots: dict[str, object]
    missing_slots: list[str]
    last_decision: str | None
    last_tool_results: list[dict[str, object]]
    extra_metadata: dict[str, object]


class AgentState(TypedDict, total=False):
    request: ChatRequest
    tenant_id: UUID
    persisted_state: PersistedConversationState
    selected_skill: str
    skill_metadata: dict[str, object]
    raw_query: str
    normalized_query: str
    recent_messages: list[dict[str, str]]
    conversation_stage: ConversationStage
    resolved_facts: dict[str, object]
    slots: dict[str, object]
    missing_slots: list[str]
    intent: IntentType
    scenario: str
    intent_confidence: float
    category_hint: str | None
    route_source: str | None
    route_stage: str | None
    recovery_reason: str | None
    router_policy: dict[str, object]
    recovery_path: list[str]
    route_status: RouteStatus
    route_conflict_reason: str | None
    should_reset_context: bool
    route_signals: dict[str, object]
    task_card: dict[str, object]
    continuity_mode: ContinuityMode
    memory_recall_target: str | None
    dialog_act: str
    understand_intent: str
    understand_confidence: float
    understand_reason: str
    understand_facts: dict[str, object]
    ready_to_execute: bool
    continue_strength: str
    one_question: str
    locked_answer: bool
    input_risk_level: str
    input_risk_tags: list[str]
    emotion: str
    urgency: float
    next_action: DecisionActionType
    response_mode: ResponseMode
    model_route: dict[str, object]
    prompt_versions: dict[str, str]
    tool_calls: list[dict[str, object]]
    tool_results: list[dict[str, object]]
    tool_status: ToolStatus
    loop_count: int
    retrieval_hits: list[RetrievalHit]
    retrieval_trace: RetrievalTrace | dict[str, object]
    retrieval_confidence: float
    confidence_level: ConfidenceLevel
    evidence_status: EvidenceStatus
    answer_alignment: AnswerAlignment
    answer_conflict_reason: str | None
    topic_signals: dict[str, object]
    answer: str
    confidence: float
    action: ActionType
    risk_level: str
    risk_tags: list[str]
    citations: list[CitationItem]
    draft_answer: str
    decision_reason: str
    clarify_reason_code: str | None
    handoff_reason: str
    handoff_payload: HandoffPayload | dict[str, object]


@dataclass(slots=True)
class WorkflowTraceNode:
    node_name: str
    input_summary: dict[str, object]
    output_summary: dict[str, object]
    status: str
    duration_ms: int | None


@dataclass(slots=True)
class WorkflowRunResult:
    response: ChatResponsePayload
    response_log_id: UUID | None
    selected_skill: str | None
    intent: str
    scenario: str | None
    category_hint: str | None
    retrieval_hits: list[RetrievalHit]
    retrieval_trace: RetrievalTrace | dict[str, object]
    retrieval_confidence: float
    confidence_level: ConfidenceLevel
    tool_calls: list[dict[str, object]]
    tool_results: list[dict[str, object]]
    tool_status: str | None
    evidence_status: str | None
    decision_reason: str | None
    prompt_versions: dict[str, str]
    model_route: dict[str, object] | None
    risk_level: str
    risk_tags: list[str]
    trace_nodes: list[WorkflowTraceNode]
    draft_answer: str
    handoff_reason: str | None
    handoff_payload: HandoffPayload | None
    state_snapshot: PersistedConversationState
    llm_calls: list[dict[str, object]] = field(default_factory=list)
