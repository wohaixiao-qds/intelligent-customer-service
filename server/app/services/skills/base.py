from __future__ import annotations

from dataclasses import dataclass, field

from app.services.agents.state import AgentState


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    name: str
    domains: tuple[str, ...] = ()
    scenarios: tuple[str, ...] = ()
    prompt_names: tuple[str, ...] = ()
    tool_names: tuple[str, ...] = ()
    metadata: dict[str, object] = field(default_factory=dict)

    def matches(self, state: AgentState) -> bool:
        scenario = str(state.get("scenario") or "").strip()
        category_hint = str(state.get("category_hint") or "").strip()
        if scenario and scenario in self.scenarios:
            return True
        if category_hint and category_hint in self.domains:
            return True
        return False

    def build_metadata(self) -> dict[str, object]:
        return {
            "domains": list(self.domains),
            "scenarios": list(self.scenarios),
            "prompt_names": list(self.prompt_names),
            "tool_names": list(self.tool_names),
            **self.metadata,
        }
