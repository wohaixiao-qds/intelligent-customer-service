from __future__ import annotations

from sqlalchemy.orm import Session

from app.policies.rules import RETRIEVAL_CONFLICT_CONFIDENCE_PENALTY
from app.schemas.retrieval import RetrievalQueryRequest
from app.services.agents.state import AgentState
from app.services.retrieval_service import search_knowledge_with_trace


def retrieve_knowledge(db: Session, tenant_id, state: AgentState) -> AgentState:
    payload = RetrievalQueryRequest(
        query=state.get("normalized_query") or state["request"].message,
        mode="hybrid",
        top_k=4,
        category=state.get("category_hint"),
    )
    result = search_knowledge_with_trace(db, tenant_id, payload)
    confidence = result.hits[0].score if result.hits else 0.0
    if result.trace.has_conflict:
        confidence = max(0.0, confidence - RETRIEVAL_CONFLICT_CONFIDENCE_PENALTY)
    return {
        "retrieval_hits": result.hits,
        "retrieval_trace": result.trace,
        "retrieval_confidence": confidence,
    }
