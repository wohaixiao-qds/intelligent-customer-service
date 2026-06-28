from __future__ import annotations

from app.services.agents.state import AgentState
from app.services.skills.registry import select_skill


def assign_skill(state: AgentState) -> AgentState:
    skill = select_skill(state)
    if skill is None:
        return {
            "selected_skill": "default",
            "skill_metadata": {
                "domains": [],
                "scenarios": [],
                "prompt_names": [],
                "tool_names": [],
                "guardrail": {},
            },
        }

    return {
        "selected_skill": skill.name,
        "skill_metadata": skill.build_metadata(),
    }
