from __future__ import annotations

from app.services.agents.state import AgentState
from app.services.skills.after_sales import AFTER_SALES_SKILL
from app.services.skills.base import SkillDefinition
from app.services.skills.transaction import TRANSACTION_SKILL

_SKILLS: dict[str, SkillDefinition] = {
    AFTER_SALES_SKILL.name: AFTER_SALES_SKILL,
    TRANSACTION_SKILL.name: TRANSACTION_SKILL,
}


def list_skills() -> list[SkillDefinition]:
    return list(_SKILLS.values())


def get_skill(name: str) -> SkillDefinition | None:
    return _SKILLS.get(name)


def select_skill(state: AgentState) -> SkillDefinition | None:
    for skill in _SKILLS.values():
        if skill.matches(state):
            return skill
    return None
