from tests.harness import judge_replay_result, load_history_replays, run_history_replay


def test_after_sales_replay_clarify_then_complete() -> None:
    case = next(
        replay
        for replay in load_history_replays()
        if replay.name == "after_sales_apply_clarify_then_complete"
    )

    run = run_history_replay(case)
    failures = judge_replay_result(case, run.turn_results)

    assert not failures, "\n".join(failures)


def test_after_sales_replay_multi_intent_then_prioritize_apply() -> None:
    case = next(
        replay
        for replay in load_history_replays()
        if replay.name == "after_sales_multi_intent_then_prioritize_apply"
    )

    run = run_history_replay(case)
    failures = judge_replay_result(case, run.turn_results)

    assert not failures, "\n".join(failures)


def test_after_sales_replay_contains_multi_intent_case() -> None:
    replays = load_history_replays()

    assert any(
        replay.name == "after_sales_multi_intent_then_prioritize_apply"
        for replay in replays
    )
