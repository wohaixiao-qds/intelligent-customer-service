from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_roles
from app.prompts import get_prompt_registry
from app.schemas.prompt import PromptPublishRequest, PromptStatePayload
from app.services.auth_service import AuthenticatedActor

router = APIRouter()


@router.get("")
def list_prompt_states(
    actor: Annotated[AuthenticatedActor, Depends(require_roles("admin"))],
) -> dict[str, object]:
    del actor
    states = [_to_payload(state).model_dump() for state in get_prompt_registry().list_states()]
    return {"code": "OK", "message": "success", "data": states}


@router.post("/publish")
def publish_prompt(
    payload: PromptPublishRequest,
    actor: Annotated[AuthenticatedActor, Depends(require_roles("admin"))],
) -> dict[str, object]:
    del actor
    try:
        state = get_prompt_registry().publish(
            payload.name,
            published_version=payload.published_version,
            rollout_version=payload.rollout_version,
            rollout_percentage=payload.rollout_percentage,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "code": "OK",
        "message": "success",
        "data": _to_payload(state).model_dump(),
    }


def _to_payload(state) -> PromptStatePayload:
    return PromptStatePayload(
        name=state.name,
        published_version=state.published_version,
        available_versions=state.available_versions,
        rollout_version=state.rollout_version,
        rollout_percentage=state.rollout_percentage,
    )
