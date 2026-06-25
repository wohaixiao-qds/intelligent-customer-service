from __future__ import annotations

from app.core.config import settings
from app.prompts import render_prompt
from app.services.agents.state import AgentState
from app.services.llm import LLMMessage, LLMRequest, get_model_gateway


def generate_answer_with_llm(
    state: AgentState,
    *,
    draft_answer: str,
    top_title: str,
    top_content: str,
    support_title: str | None = None,
    support_content: str | None = None,
) -> str | None:
    if not settings.llm_response_enabled:
        return None

    request = state["request"]
    prompt = render_prompt(
        "response_llm",
        message=request.message,
        draft_answer=draft_answer,
        top_title=top_title,
        top_content=top_content,
        support_title=support_title or "",
        support_content=support_content or "",
    )
    response = get_model_gateway().generate(
        LLMRequest(
            task="response",
            messages=[
                LLMMessage(role="system", content=prompt),
                LLMMessage(role="user", content=request.message),
            ],
            response_format="text",
            metadata={"component": "response_llm"},
        ),
        model_route=state.get("model_route"),
    )
    answer = response.output_text.strip()
    return answer or None
