from tests.harness import judge_result, run_scenario_case
from tests.harness.after_sales_eval_loader import load_after_sales_eval_scenarios


def test_after_sales_prompt_rollout_uses_published_prompt_without_selector() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC011"
    )
    scenario = scenario.model_copy(
        update={
            "prompt_publish_state": {
                "clarify_after_sales_apply": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                }
            },
            "expectations": scenario.expectations.model_copy(
                update={
                    "prompt_versions": {
                        "domain_router_llm": "v1",
                        "after_sales_router_llm": "v1",
                        "clarify_after_sales_apply": "v1",
                    }
                }
            ),
        }
    )

    result = run_scenario_case(scenario)
    failures = judge_result(scenario, result)

    assert not failures, "\n".join(failures)
    assert "为了帮你继续发起售后" in result.response.answer
    assert "三个关键信息" in result.response.answer


def test_after_sales_prompt_rollout_uses_rollout_prompt_with_selector() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC011"
    )
    scenario = scenario.model_copy(
        update={
            "prompt_selector": "after-sales-rollout-user",
            "prompt_publish_state": {
                "clarify_after_sales_apply": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                }
            },
            "expectations": scenario.expectations.model_copy(
                update={
                    "prompt_versions": {
                        "domain_router_llm": "v1",
                        "after_sales_router_llm": "v1",
                        "clarify_after_sales_apply": "v2",
                    }
                }
            ),
        }
    )

    result = run_scenario_case(scenario)
    failures = judge_result(scenario, result)

    assert not failures, "\n".join(failures)
    assert "为了继续处理这笔售后申请" in result.response.answer
    assert "1." in result.response.answer


def test_after_sales_router_prompt_rollout_uses_published_versions_without_selector() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC021"
    )
    scenario = scenario.model_copy(
        update={
            "prompt_publish_state": {
                "domain_router_llm": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                },
                "after_sales_router_llm": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                },
            },
            "expectations": scenario.expectations.model_copy(
                update={
                    "prompt_versions": {
                        "domain_router_llm": "v1",
                        "after_sales_router_llm": "v1",
                    }
                }
            ),
        }
    )

    result = run_scenario_case(scenario)
    failures = judge_result(scenario, result)

    assert not failures, "\n".join(failures)
    assert result.prompt_versions["domain_router_llm"] == "v1"
    assert result.prompt_versions["after_sales_router_llm"] == "v1"


def test_after_sales_router_prompt_rollout_uses_rollout_versions_with_selector() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC021"
    )
    scenario = scenario.model_copy(
        update={
            "prompt_selector": "after-sales-router-rollout-user",
            "prompt_publish_state": {
                "domain_router_llm": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                },
                "after_sales_router_llm": {
                    "published_version": "v1",
                    "rollout_version": "v2",
                    "rollout_percentage": 100,
                },
            },
            "expectations": scenario.expectations.model_copy(
                update={
                    "prompt_versions": {
                        "domain_router_llm": "v2",
                        "after_sales_router_llm": "v2",
                    }
                }
            ),
        }
    )

    result = run_scenario_case(scenario)
    failures = judge_result(scenario, result)

    assert not failures, "\n".join(failures)
    assert result.prompt_versions["domain_router_llm"] == "v2"
    assert result.prompt_versions["after_sales_router_llm"] == "v2"
