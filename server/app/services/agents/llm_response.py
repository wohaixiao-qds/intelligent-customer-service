from __future__ import annotations

from app.core.config import settings
from app.prompts import prompt_selector_from_state, render_prompt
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
    selector = prompt_selector_from_state(state)
    prompt = render_prompt(
        "response_llm",
        selector=selector,
        message=request.message,
        draft_answer=draft_answer,
        top_title=top_title,
        top_content=top_content,
        support_title=support_title or "",
        support_content=support_content or "",
    )
    try:
        response = get_model_gateway().generate(
            LLMRequest(
                task="response",
                messages=[
                    LLMMessage(role="system", content=prompt),
                    LLMMessage(role="user", content=f"/no_think\n{request.message}"),
                ],
                response_format="text",
                temperature=0.35,
                top_p=0.9,
                repetition_penalty=1.12,
                metadata={"component": "response_llm"},
            ),
            model_route=state.get("model_route"),
        )
        answer = response.output_text.strip()
    except Exception:
        # LLM 改写属于增强能力，失败时降级回模板答复，不影响主链路。
        return None

    return answer or None
