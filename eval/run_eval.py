from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field
from sqlalchemy import func, select

ROOT_DIR = Path(__file__).resolve().parents[1]
SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from app.db.session import SessionLocal
from app.models.auth import Tenant
from app.models.knowledge import KnowledgeDocument
from app.schemas.chat import ChatRequest
from app.schemas.retrieval import RetrievalQueryRequest
from app.services.agent_workflow import run_chat_workflow
from app.services.retrieval_service import search_knowledge_with_trace

DEFAULT_CASE_FILE = ROOT_DIR / "eval" / "golden_cases.json"
DEFAULT_TENANT_SLUG = "demo-enterprise"


class GoldenCase(BaseModel):
    id: str
    bucket: str
    question: str
    expected_action: str
    expected_retrieval_titles: list[str] = Field(default_factory=list)
    expected_citation_titles: list[str] = Field(default_factory=list)
    expected_low_confidence: bool = False
    notes: str | None = None


@dataclass(slots=True)
class EvalCaseResult:
    case_id: str
    bucket: str
    question: str
    expected_action: str
    actual_action: str
    retrieval_titles: list[str]
    citation_titles: list[str]
    confidence_level: str
    recall_pass: bool
    citation_pass: bool | None
    low_confidence: bool


def load_cases(path: Path) -> list[GoldenCase]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [GoldenCase.model_validate(item) for item in payload]


def resolve_tenant_id(tenant_slug: str) -> tuple[str, object]:
    with SessionLocal() as db:
        tenant = db.scalars(select(Tenant).where(Tenant.slug == tenant_slug)).first()
        if tenant is None:
            raise SystemExit(
                "Tenant not found. Run `npm run seed:auth` and `npm run seed:demo` first."
            )

        published_count = db.scalar(
            select(func.count())
            .select_from(KnowledgeDocument)
            .where(
                KnowledgeDocument.tenant_id == tenant.id,
                KnowledgeDocument.status == "published",
            )
        )
        if not published_count:
            raise SystemExit(
                "No published knowledge found for the tenant. Run `npm run seed:demo` first."
            )

        return tenant.name, tenant.id


def evaluate_case(case: GoldenCase, tenant_id) -> EvalCaseResult:
    with SessionLocal() as db:
        retrieval_result = search_knowledge_with_trace(
            db,
            tenant_id,
            RetrievalQueryRequest(query=case.question, mode="hybrid", top_k=3),
        )
        retrieval_titles = [hit.title for hit in retrieval_result.hits[:3]]
        recall_pass = any(
            title in set(case.expected_retrieval_titles) for title in retrieval_titles
        )

        workflow_result = run_chat_workflow(
            db,
            tenant_id,
            ChatRequest(session_id=uuid4(), message=case.question),
            persisted_state={},
        )
        citation_titles = [citation.title for citation in workflow_result.response.citations]
        citation_pass = None
        if case.expected_citation_titles:
            expected_titles = set(case.expected_citation_titles)
            citation_pass = any(title in expected_titles for title in citation_titles)

        confidence_level = str(workflow_result.confidence_level)
        low_confidence = confidence_level == "low"

        return EvalCaseResult(
            case_id=case.id,
            bucket=case.bucket,
            question=case.question,
            expected_action=case.expected_action,
            actual_action=workflow_result.response.action,
            retrieval_titles=retrieval_titles,
            citation_titles=citation_titles,
            confidence_level=confidence_level,
            recall_pass=recall_pass,
            citation_pass=citation_pass,
            low_confidence=low_confidence,
        )


def format_ratio(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "n/a"
    return f"{numerator}/{denominator} ({(numerator / denominator) * 100:.1f}%)"


def main() -> None:
    case_file = DEFAULT_CASE_FILE
    tenant_slug = DEFAULT_TENANT_SLUG

    cases = load_cases(case_file)
    tenant_name, tenant_id = resolve_tenant_id(tenant_slug)
    results = [evaluate_case(case, tenant_id) for case in cases]

    recall_hit_count = sum(1 for item in results if item.recall_pass)
    citation_results = [item for item in results if item.citation_pass is not None]
    citation_hit_count = sum(1 for item in citation_results if item.citation_pass)
    low_confidence_count = sum(1 for item in results if item.low_confidence)
    low_confidence_cases = [item.case_id for item in results if item.low_confidence]

    print("Enterprise RAG Eval")
    print(f"Tenant: {tenant_name} ({tenant_slug})")
    print(f"Golden Cases: {len(cases)}")
    print(f"Recall@3: {format_ratio(recall_hit_count, len(results))}")
    print(
        "Citation Accuracy: "
        f"{format_ratio(citation_hit_count, len(citation_results))}"
    )
    print(f"Low Confidence Case Count: {low_confidence_count}")
    print(f"Low Confidence Cases: {', '.join(low_confidence_cases) if low_confidence_cases else 'none'}")

    print("\nCase Details")
    for item in results:
        citation_mark = "-"
        if item.citation_pass is True:
            citation_mark = "pass"
        elif item.citation_pass is False:
            citation_mark = "fail"

        recall_mark = "pass" if item.recall_pass else "fail"
        print(
            f"[{item.case_id}] bucket={item.bucket} action={item.actual_action}/{item.expected_action} "
            f"recall={recall_mark} citation={citation_mark} confidence={item.confidence_level}"
        )
        print(f"  q: {item.question}")
        print(f"  top3: {', '.join(item.retrieval_titles) if item.retrieval_titles else 'none'}")
        print(f"  citations: {', '.join(item.citation_titles) if item.citation_titles else 'none'}")


if __name__ == "__main__":
    main()
