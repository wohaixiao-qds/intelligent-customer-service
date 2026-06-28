from tests.harness import (
    judge_replay_result,
    load_history_replays,
    run_history_replay,
)


def test_history_replay_harness_cases() -> None:
    failures: list[str] = []

    for replay in load_history_replays():
        run = run_history_replay(replay)
        replay_failures = judge_replay_result(replay, run.turn_results)
        failures.extend(f"{replay.name}: {failure}" for failure in replay_failures)

    assert not failures, "\n".join(failures)


def test_history_replay_carries_state_across_turns() -> None:
    replay = next(
        item
        for item in load_history_replays()
        if item.name == "order_tracking_clarify_then_success"
    )

    run = run_history_replay(replay)

    assert run.turn_results[0].response.action == "clarify"
    assert "order_id" in run.turn_results[0].state_snapshot["missing_slots"]
    assert run.turn_results[1].tool_calls[0]["tool_name"] == "query_logistics"
    assert run.turn_results[1].state_snapshot["resolved_facts"]["order_id"] == "A123456"
