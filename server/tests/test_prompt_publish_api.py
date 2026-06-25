from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.api.dependencies.auth import get_current_actor
from app.main import app
from app.prompts import get_prompt_registry, set_prompt_registry
from app.prompts.registry import PromptRegistry
from app.services.auth_service import AuthenticatedActor


def test_prompt_publish_api_updates_rollout_state(tmp_path) -> None:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "clarify_order_tracking.v1.txt").write_text("v1 template", encoding="utf-8")
    (template_dir / "clarify_order_tracking.v2.txt").write_text("v2 template", encoding="utf-8")
    registry = PromptRegistry(
        template_dir=template_dir,
        state_file=tmp_path / "states.json",
    )
    previous_registry = get_prompt_registry()
    set_prompt_registry(registry)

    actor = AuthenticatedActor(
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        tenant_name="Demo",
        tenant_slug="demo",
        tenant_status="active",
        user_id=UUID("00000000-0000-0000-0000-000000000002"),
        email="admin@demo.local",
        full_name="Demo Admin",
        user_status="active",
        role="admin",
    )

    app.dependency_overrides[get_current_actor] = lambda: actor
    try:
        with TestClient(app) as client:
            publish_response = client.post(
                "/api/prompts/publish",
                json={
                    "name": "clarify_order_tracking",
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 25,
                },
            )
            list_response = client.get("/api/prompts")
    finally:
        app.dependency_overrides.clear()
        set_prompt_registry(previous_registry)

    assert publish_response.status_code == 200
    published = publish_response.json()["data"]
    assert published["rollout_version"] == "v2"
    assert published["rollout_percentage"] == 25

    assert list_response.status_code == 200
    states = list_response.json()["data"]
    assert states[0]["name"] == "clarify_order_tracking"
    assert states[0]["published_version"] == "v1"
