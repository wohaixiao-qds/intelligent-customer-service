from __future__ import annotations

from sqlalchemy.orm import Session

from app.schemas.chat import ChatRequest
from app.services.agents.runtime import run_agent_runtime
from app.services.agents.state import AgentState as WorkflowState
from app.services.agents.state import WorkflowRunResult, WorkflowTraceNode

__all__ = [
    "WorkflowState",
    "WorkflowRunResult",
    "WorkflowTraceNode",
    "run_chat_workflow",
]


def run_chat_workflow(
    db: Session,
    tenant_id,
    request: ChatRequest,
    *,
    persisted_state: dict[str, object] | None = None,
) -> WorkflowRunResult:
    return run_agent_runtime(
        db,
        tenant_id,
        request,
        persisted_state=persisted_state,
    )
