from __future__ import annotations

import pytest

from src.loop import LoopState, StopReason, decide_stop


def state(**overrides: object) -> LoopState:
    values: dict[str, object] = {
        "iteration": 1,
        "max_iterations": 5,
        "verify_passed": False,
        "repeated_failure": 1,
        "no_progress_limit": 2,
        "tokens_used": 100,
        "token_cap": 50_000,
        "requests_used": 1,
        "request_cap": None,
    }
    values.update(overrides)
    return LoopState(**values)  # type: ignore[arg-type]


def test_passing_verifier_wins_over_every_cap() -> None:
    assert (
        decide_stop(
            state(
                verify_passed=True,
                iteration=5,
                max_iterations=5,
                repeated_failure=99,
                tokens_used=10**6,
                requests_used=99,
                request_cap=1,
            )
        )
        is StopReason.SUCCESS
    )


def test_keeps_going_while_everything_is_under_control() -> None:
    assert decide_stop(state()) is None


def test_stops_at_max_iterations() -> None:
    assert decide_stop(state(iteration=5, max_iterations=5)) is StopReason.MAX_ITERATIONS


def test_stops_on_repeated_identical_failure() -> None:
    assert decide_stop(state(repeated_failure=2, no_progress_limit=2)) is StopReason.NO_PROGRESS


def test_stops_on_token_cap() -> None:
    assert decide_stop(state(tokens_used=50_000, token_cap=50_000)) is StopReason.TOKEN_CAP


def test_token_cap_can_be_disabled() -> None:
    assert decide_stop(state(tokens_used=10**6, token_cap=None)) is None


def test_stops_on_request_cap() -> None:
    assert decide_stop(state(requests_used=3, request_cap=3)) is StopReason.REQUEST_CAP


def test_no_progress_is_reported_before_a_cap() -> None:
    stop = decide_stop(
        state(
            repeated_failure=2,
            tokens_used=50_000,
            token_cap=50_000,
            requests_used=3,
            request_cap=3,
        )
    )

    assert stop is StopReason.NO_PROGRESS


def test_max_iterations_is_reported_before_a_cap() -> None:
    stop = decide_stop(
        state(iteration=5, max_iterations=5, tokens_used=50_000, token_cap=50_000)
    )

    assert stop is StopReason.MAX_ITERATIONS


@pytest.mark.parametrize(
    ("repeated", "limit", "expected"),
    [(1, 2, None), (2, 2, StopReason.NO_PROGRESS), (3, 3, StopReason.NO_PROGRESS)],
)
def test_no_progress_respects_the_configured_limit(
    repeated: int, limit: int, expected: StopReason | None
) -> None:
    assert decide_stop(state(repeated_failure=repeated, no_progress_limit=limit)) is expected
