from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class HarnessScenarioMessage(BaseModel):
    role: str
    content: str


class HarnessRetrievalHitSpec(BaseModel):
    title: str
    category: str
    content: str
    score: float
    source_type: str = "hybrid"
    source: str = "harness"


class HarnessToolResultSpec(BaseModel):
    tool_name: str
    status: str
    data: dict[str, Any] = Field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None


class HarnessExpectation(BaseModel):
    action: str
    intent: str | None = None
    scenario: str | None = None
    route_status: str | None = None
    route_conflict_contains: str | None = None
    tool_names: list[str] = Field(default_factory=list)
    recovery_path: list[str] = Field(default_factory=list)
    required_citations: list[str] = Field(default_factory=list)
    forbidden_citations: list[str] = Field(default_factory=list)
    answer_contains: list[str] = Field(default_factory=list)
    risk_level: str | None = None
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    # Phase 3 LLM-judge: optional per-dimension score floors (0..1). Evaluated
    # by run_judge_baseline (real LLM or cassette replay), not the structural
    # judge used in pytest.
    quality: dict[str, float] = Field(default_factory=dict)


class HarnessScenarioCase(BaseModel):
    name: str
    message: str
    recent_messages: list[HarnessScenarioMessage] = Field(default_factory=list)
    persisted_state: dict[str, Any] = Field(default_factory=dict)
    prompt_selector: str | None = None
    prompt_publish_state: dict[str, dict[str, Any]] = Field(default_factory=dict)
    llm_router_payload: dict[str, Any] | list[dict[str, Any]] | None = None
    understand_payload: dict[str, Any] | None = None
    synthesize_payload: str | None = None
    retrieval_hits: list[HarnessRetrievalHitSpec] = Field(default_factory=list)
    tool_results: list[HarnessToolResultSpec] = Field(default_factory=list)
    expectations: HarnessExpectation


def scenario_dir() -> Path:
    return Path(__file__).resolve().parent / "scenarios"


class HarnessReplayTurn(BaseModel):
    message: str
    prompt_selector: str | None = None
    prompt_publish_state: dict[str, dict[str, Any]] = Field(default_factory=dict)
    llm_router_payload: dict[str, Any] | list[dict[str, Any]] | None = None
    understand_payload: dict[str, Any] | None = None
    synthesize_payload: str | None = None
    retrieval_hits: list[HarnessRetrievalHitSpec] = Field(default_factory=list)
    tool_results: list[HarnessToolResultSpec] = Field(default_factory=list)
    expectations: HarnessExpectation | None = None


class HarnessReplayCase(BaseModel):
    name: str
    source: str | None = None
    issue_type: str | None = None
    initial_recent_messages: list[HarnessScenarioMessage] = Field(default_factory=list)
    initial_persisted_state: dict[str, Any] = Field(default_factory=dict)
    turns: list[HarnessReplayTurn] = Field(default_factory=list)


def replay_dir() -> Path:
    return Path(__file__).resolve().parent / "replays"
