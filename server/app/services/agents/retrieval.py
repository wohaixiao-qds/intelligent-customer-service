from __future__ import annotations

from sqlalchemy.orm import Session

from app.policies.rules import RETRIEVAL_CONFLICT_CONFIDENCE_PENALTY
from app.schemas.retrieval import RetrievalQueryRequest
from app.services.agents.state import AgentState
from app.services.retrieval_service import search_knowledge_with_trace

_RETRIEVAL_CATEGORIES = {"product", "policy", "campaign", "sop"}
_SCENARIO_KNOWLEDGE_TYPES = {
    "policy_qa": ["policy"],
    "sop_qa": ["sop"],
    "product_qa": ["product_spec"],
    "campaign_qa": ["campaign"],
}
_TOPIC_DOMAIN_MAP = {
    "order": "order",
    "refund": "refund",
    "campaign": "campaign",
    "after_sales": "after_sales",
    "complaint": "complaint",
    "product": "product",
}
_DOMAIN_STAGE_MAP = {
    "product": "pre_purchase",
    "campaign": "pre_purchase",
    "order": "post_payment",
    "refund": "refund",
    "after_sales": "after_sales",
    "complaint": "complaint",
}


def retrieve_knowledge(db: Session, tenant_id, state: AgentState) -> AgentState:
    raw_category_hint = str(state.get("category_hint") or "").strip()
    category = raw_category_hint if raw_category_hint in _RETRIEVAL_CATEGORIES else None
    knowledge_types = _resolve_knowledge_types(state, category)
    domain_candidates = _resolve_domain_candidates(state, raw_category_hint)
    journey_stage = _resolve_journey_stage(state, domain_candidates)
    payload = RetrievalQueryRequest(
        query=state.get("normalized_query") or state["request"].message,
        mode="hybrid",
        top_k=4,
        category=category,
        knowledge_types=knowledge_types,
        domain_candidates=domain_candidates,
        journey_stage=journey_stage,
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


def _resolve_knowledge_types(state: AgentState, category: str | None) -> list[str]:
    if category == "product":
        return ["product_spec"]
    if category in {"policy", "sop", "campaign"}:
        return [category]

    scenario = str(state.get("scenario") or "").strip()
    return list(_SCENARIO_KNOWLEDGE_TYPES.get(scenario) or [])


def _resolve_domain_candidates(state: AgentState, raw_category_hint: str) -> list[str]:
    domains: list[str] = []
    if raw_category_hint == "after_sales":
        domains.append("after_sales")

    route_signals = dict(state.get("route_signals") or {})
    for topic in list(route_signals.get("detected_topics") or []):
        if not isinstance(topic, str):
            continue
        domain = _TOPIC_DOMAIN_MAP.get(topic)
        if domain and domain not in domains:
            domains.append(domain)

    return domains


def _resolve_journey_stage(state: AgentState, domain_candidates: list[str]) -> str | None:
    scenario = str(state.get("scenario") or "").strip()
    if scenario == "campaign_qa":
        return "pre_purchase"
    for domain in domain_candidates:
        stage = _DOMAIN_STAGE_MAP.get(domain)
        if stage:
            return stage
    return None
