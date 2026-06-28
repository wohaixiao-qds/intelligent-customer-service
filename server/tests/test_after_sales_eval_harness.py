from tests.harness import judge_result, run_scenario_case
from tests.harness.after_sales_eval_loader import load_after_sales_eval_scenarios


def test_after_sales_eval_harness_cases() -> None:
    failures: list[str] = []

    for scenario in load_after_sales_eval_scenarios():
        result = run_scenario_case(scenario)
        scenario_failures = judge_result(scenario, result)
        failures.extend(f"{scenario.name}: {failure}" for failure in scenario_failures)

    assert not failures, "\n".join(failures)


def test_after_sales_eval_contains_low_confidence_recovery_cases() -> None:
    scenarios = load_after_sales_eval_scenarios()

    low_confidence_cases = [
        scenario
        for scenario in scenarios
        if scenario.expectations.recovery_path == ["llm_primary", "clarify_ready"]
    ]

    assert low_confidence_cases


def test_after_sales_eval_contains_route_status_boundary_cases() -> None:
    scenarios = load_after_sales_eval_scenarios()

    ambiguous_cases = [
        scenario
        for scenario in scenarios
        if scenario.expectations.route_status == "ambiguous"
    ]

    assert ambiguous_cases
