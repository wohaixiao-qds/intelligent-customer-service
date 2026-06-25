from tests.harness import judge_result, load_scenarios, run_scenario_case


def test_runtime_harness_scenarios() -> None:
    failures: list[str] = []

    for scenario in load_scenarios():
        result = run_scenario_case(scenario)
        scenario_failures = judge_result(scenario, result)
        failures.extend(f"{scenario.name}: {failure}" for failure in scenario_failures)

    assert not failures, "\n".join(failures)
