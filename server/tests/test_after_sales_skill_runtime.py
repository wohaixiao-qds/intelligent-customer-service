from tests.harness import run_scenario_case
from tests.harness.after_sales_eval_loader import load_after_sales_eval_scenarios


def test_after_sales_runtime_selects_after_sales_skill_for_eval_cases() -> None:
    scenarios = load_after_sales_eval_scenarios()
    checked = 0

    for scenario in scenarios:
        result = run_scenario_case(scenario)
        assert result.selected_skill == "after_sales"
        extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
        assert extra_metadata.get("selected_skill") == "after_sales"
        checked += 1

    assert checked > 0


def test_after_sales_runtime_snapshot_persists_router_policy_and_recovery_path() -> None:
    scenario = load_after_sales_eval_scenarios()[10]
    result = run_scenario_case(scenario)

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    assert extra_metadata.get("selected_skill") == "after_sales"
    assert extra_metadata.get("router_policy")
    assert extra_metadata.get("recovery_path") == ["llm_primary", "clarify_ready"]


def test_after_sales_runtime_snapshot_persists_prompt_versions_and_skill_metadata() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC015"
    )
    result = run_scenario_case(scenario)

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    prompt_versions = dict(extra_metadata.get("prompt_versions") or {})
    skill_metadata = dict(extra_metadata.get("skill_metadata") or {})

    assert "domain_router_llm" in prompt_versions
    assert "after_sales_router_llm" in prompt_versions
    assert skill_metadata.get("description")
    assert "after_sales_progress" in list(skill_metadata.get("scenarios") or [])


def test_after_sales_runtime_snapshot_persists_router_source_stage_and_recovery_reason() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC011"
    )
    result = run_scenario_case(scenario)

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    assert extra_metadata.get("route_source") == "llm_primary"
    assert extra_metadata.get("route_stage") == "domain_then_after_sales_router_llm"
    assert extra_metadata.get("recovery_reason") == "low_confidence:0.58"
