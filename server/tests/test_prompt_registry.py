import pytest

from app.prompts import render_prompt
from app.prompts.registry import PromptRegistry, get_prompt_registry


def test_prompt_registry_loads_filesystem_template() -> None:
    template = get_prompt_registry().get("clarify_order_tracking")

    assert template.version == "v1"
    assert "订单号" in template.body


def test_render_prompt_fills_variables() -> None:
    answer = render_prompt(
        "tool_order_tracking_answer",
        latest_node="上海分拨中心",
        estimated_delivery="明天 18:00 前",
    )

    assert "上海分拨中心" in answer
    assert "明天 18:00 前" in answer


def test_render_prompt_raises_for_missing_variables() -> None:
    with pytest.raises(KeyError):
        render_prompt("clarify_generic")


def test_prompt_registry_resolves_rollout_version_by_selector(tmp_path) -> None:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "clarify_order_tracking.v1.txt").write_text("v1 template", encoding="utf-8")
    (template_dir / "clarify_order_tracking.v2.txt").write_text("v2 template", encoding="utf-8")
    registry = PromptRegistry(
        template_dir=template_dir,
        state_file=tmp_path / "states.json",
    )

    state = registry.publish(
        "clarify_order_tracking",
        published_version="v1",
        rollout_version="v2",
        rollout_percentage=100,
    )

    assert state.published_version == "v1"
    assert state.rollout_version == "v2"
    assert registry.get("clarify_order_tracking").version == "v1"
    assert registry.get("clarify_order_tracking", selector="session-a").version == "v2"
