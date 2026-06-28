from tests.harness import run_scenario_case
from tests.harness.after_sales_eval_loader import load_after_sales_eval_scenarios


def test_after_sales_runtime_trace_includes_skill_router_node() -> None:
    scenario = load_after_sales_eval_scenarios()[0]
    result = run_scenario_case(scenario)

    node_names = [node.node_name for node in result.trace_nodes]
    assert "skill_router" in node_names

    skill_router_node = next(node for node in result.trace_nodes if node.node_name == "skill_router")
    assert skill_router_node.output_summary["selected_skill"] == "after_sales"


def test_after_sales_runtime_trace_exposes_router_recovery_path() -> None:
    scenario = load_after_sales_eval_scenarios()[0]
    result = run_scenario_case(scenario)

    router_node = next(node for node in result.trace_nodes if node.node_name == "router")
    output_summary = dict(router_node.output_summary)

    assert "recovery_path" in output_summary
    assert output_summary["recovery_path"]


def test_after_sales_runtime_trace_exposes_prompt_versions_and_router_policy() -> None:
    scenario = load_after_sales_eval_scenarios()[10]
    result = run_scenario_case(scenario)

    router_node = next(node for node in result.trace_nodes if node.node_name == "router")
    router_output = dict(router_node.output_summary)
    assert "router_policy" in router_output
    assert router_output["router_policy"]["domain"] == "after_sales"
    assert router_output["route_source"] == "llm_primary"
    assert router_output["route_stage"] == "domain_then_after_sales_router_llm"

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    prompt_versions = dict(extra_metadata.get("prompt_versions") or {})
    assert "domain_router_llm" in prompt_versions
    assert "after_sales_router_llm" in prompt_versions
    assert extra_metadata.get("route_source") == "llm_primary"
    assert extra_metadata.get("route_stage") == "domain_then_after_sales_router_llm"


def test_after_sales_runtime_trace_exposes_tool_and_skill_dimensions() -> None:
    scenario = next(
        item for item in load_after_sales_eval_scenarios() if item.name == "ASGC015"
    )
    result = run_scenario_case(scenario)

    tool_planner_node = next(node for node in result.trace_nodes if node.node_name == "tool_planner")
    tool_executor_node = next(node for node in result.trace_nodes if node.node_name == "tool_executor")

    assert tool_planner_node.input_summary["scenario"] == "after_sales_progress"
    assert tool_executor_node.output_summary["tool_results"][0]["tool_name"] == "query_after_sales_case"

    extra_metadata = dict(result.state_snapshot.get("extra_metadata") or {})
    assert extra_metadata.get("selected_skill") == "after_sales"
    assert extra_metadata.get("policy_version")
