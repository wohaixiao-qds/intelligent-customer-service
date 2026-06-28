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


def test_prompt_registry_uses_published_version_without_selector(tmp_path) -> None:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "clarify_after_sales_apply.v1.txt").write_text("v1 template", encoding="utf-8")
    (template_dir / "clarify_after_sales_apply.v2.txt").write_text("v2 template", encoding="utf-8")
    registry = PromptRegistry(
        template_dir=template_dir,
        state_file=tmp_path / "states.json",
    )

    registry.publish(
        "clarify_after_sales_apply",
        published_version="v1",
        rollout_version="v2",
        rollout_percentage=100,
    )

    assert registry.get("clarify_after_sales_apply").version == "v1"
    assert registry.get("clarify_after_sales_apply", selector="after-sales-user").version == "v2"


def test_after_sales_router_prompt_includes_multi_intent_priority_examples() -> None:
    template = get_prompt_registry().get("after_sales_router_llm")

    assert "先处理售后申请" in template.body
    assert "拒保结果我不认可" in template.body
    assert "我要换货，退货怎么寄回" in template.body


def test_domain_router_prompt_includes_after_sales_followup_priority_guidance() -> None:
    template = get_prompt_registry().get("domain_router_llm")

    assert "先处理售后申请" in template.body
    assert "一级仍应识别为 `after_sales`" in template.body


def test_prompt_registry_supports_after_sales_router_rollout_versions(tmp_path) -> None:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "after_sales_router_llm.v1.txt").write_text("router v1", encoding="utf-8")
    (template_dir / "after_sales_router_llm.v2.txt").write_text("router v2", encoding="utf-8")
    registry = PromptRegistry(
        template_dir=template_dir,
        state_file=tmp_path / "states.json",
    )

    registry.publish(
        "after_sales_router_llm",
        published_version="v1",
        rollout_version="v2",
        rollout_percentage=100,
    )

    assert registry.get("after_sales_router_llm").version == "v1"
    assert registry.get("after_sales_router_llm", selector="router-rollout-user").version == "v2"


def test_prompt_registry_supports_domain_router_rollout_versions(tmp_path) -> None:
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    (template_dir / "domain_router_llm.v1.txt").write_text("domain v1", encoding="utf-8")
    (template_dir / "domain_router_llm.v2.txt").write_text("domain v2", encoding="utf-8")
    registry = PromptRegistry(
        template_dir=template_dir,
        state_file=tmp_path / "states.json",
    )

    registry.publish(
        "domain_router_llm",
        published_version="v1",
        rollout_version="v2",
        rollout_percentage=100,
    )

    assert registry.get("domain_router_llm").version == "v1"
    assert registry.get("domain_router_llm", selector="domain-rollout-user").version == "v2"
