from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from src.llm import DailyCapExceeded, DailyTokenBudgetExceeded, DailyUsageTracker


def tracker_at(
    tmp_path: Path,
    *,
    request_cap: int = 200,
    token_cap: int | None = None,
    clock=date.today,
    timestamp=None,
) -> DailyUsageTracker:
    kwargs = {}
    if timestamp is not None:
        kwargs["timestamp"] = timestamp
    return DailyUsageTracker(
        tmp_path / "requests.json",
        request_cap=request_cap,
        token_cap=token_cap,
        clock=clock,
        **kwargs,
    )


def test_tracker_starts_empty(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, request_cap=3)

    assert tracker.usage("gemini").requests == 0
    assert tracker.usage("gemini").total_tokens == 0
    assert tracker.remaining_requests("gemini") == 3


def test_reserve_increments_and_persists(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    tracker = DailyUsageTracker(
        path, request_cap=3, clock=lambda: date(2026, 11, 3)
    )

    assert tracker.reserve_request("gemini") == 1
    assert tracker.reserve_request("gemini") == 2
    assert path.exists()

    reopened = DailyUsageTracker(path, request_cap=3, clock=lambda: date(2026, 11, 3))
    assert reopened.usage("gemini").requests == 2
    assert reopened.remaining_requests("gemini") == 1


def test_counter_is_per_provider(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, request_cap=2)

    tracker.reserve_request("gemini")
    tracker.reserve_request("gemini")

    assert tracker.remaining_requests("gemini") == 0
    assert tracker.remaining_requests("groq") == 2
    with pytest.raises(DailyCapExceeded):
        tracker.reserve_request("gemini")


def test_cap_is_enforced(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, request_cap=1)
    tracker.reserve_request("gemini")

    with pytest.raises(DailyCapExceeded, match="1/1"):
        tracker.reserve_request("gemini")


def test_counter_resets_on_a_new_day(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    today = DailyUsageTracker(
        path, request_cap=2, token_cap=100, clock=lambda: date(2026, 11, 3)
    )
    today.reserve_request("gemini")
    today.record_tokens("gemini", 10, 5)

    tomorrow = DailyUsageTracker(
        path, request_cap=2, token_cap=100, clock=lambda: date(2026, 11, 4)
    )

    assert tomorrow.usage("gemini").requests == 0
    assert tomorrow.usage("gemini").total_tokens == 0
    assert tomorrow.remaining_requests("gemini") == 2


def test_corrupt_state_file_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    path.write_text("{not json", encoding="utf-8")

    tracker = DailyUsageTracker(path, request_cap=2)

    assert tracker.usage("gemini").requests == 0
    assert tracker.reserve_request("gemini") == 1


def test_each_provider_has_its_own_counter_and_cap(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    gemini = DailyUsageTracker(path, request_cap=20)
    groq = DailyUsageTracker(path, request_cap=200)

    for _ in range(20):
        gemini.reserve_request("gemini")
    with pytest.raises(DailyCapExceeded):
        gemini.reserve_request("gemini")

    assert groq.remaining_requests("groq") == 200
    assert groq.reserve_request("groq") == 1
    assert gemini.usage("gemini").requests == 20
    assert groq.usage("groq").requests == 1


def test_mark_exhausted_blocks_further_requests_for_the_day(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    tracker = DailyUsageTracker(path, request_cap=200, clock=lambda: date(2026, 11, 3))
    tracker.mark_exhausted("gemini")

    assert tracker.is_blocked("gemini")
    assert not tracker.is_blocked("groq")
    with pytest.raises(DailyCapExceeded, match="daily quota"):
        tracker.reserve_request("gemini")

    reopened = DailyUsageTracker(path, request_cap=200, clock=lambda: date(2026, 11, 3))
    assert reopened.is_blocked("gemini")

    tomorrow = DailyUsageTracker(path, request_cap=200, clock=lambda: date(2026, 11, 4))
    assert not tomorrow.is_blocked("gemini")
    assert tomorrow.reserve_request("gemini") == 1


def test_tokens_are_summed_and_persisted_per_provider(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    tracker = DailyUsageTracker(path, request_cap=10, token_cap=1_000)

    tracker.record_tokens("gemini", 100, 20)
    tracker.record_tokens("gemini", 50, 5)
    tracker.record_tokens("groq", 7, 3)

    usage = tracker.usage("gemini")
    assert (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens) == (150, 25, 175)
    assert tracker.remaining_tokens("gemini") == 1_000 - 175

    reopened = DailyUsageTracker(path, request_cap=10, token_cap=1_000)
    assert reopened.usage("gemini").total_tokens == 175
    assert reopened.usage("groq").total_tokens == 10


def test_token_budget_blocks_before_the_next_request(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, token_cap=100)
    tracker.record_tokens("gemini", 60, 40)

    with pytest.raises(DailyTokenBudgetExceeded, match="100/100"):
        tracker.ensure_token_budget("gemini")

    # another provider is unaffected
    tracker.ensure_token_budget("groq")


def test_token_budget_under_the_cap_allows_requests(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, token_cap=100)
    tracker.record_tokens("gemini", 60, 20)

    tracker.ensure_token_budget("gemini")


def test_no_token_cap_never_blocks(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, token_cap=None)
    tracker.record_tokens("gemini", 1_000_000, 500_000)

    assert tracker.remaining_tokens("gemini") is None
    tracker.ensure_token_budget("gemini")


def test_negative_token_counts_are_clamped(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path)

    tracker.record_tokens("gemini", -5, -3)

    assert tracker.usage("gemini").total_tokens == 0


def test_last_request_time_is_persisted_per_provider(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    tracker = DailyUsageTracker(
        path, request_cap=10, clock=lambda: date(2026, 11, 3), timestamp=lambda: 1000.0
    )
    tracker.reserve_request("gemini")

    assert tracker.last_request_at("gemini") == 1000.0
    assert tracker.last_request_at("groq") == 0.0

    reopened = DailyUsageTracker(path, request_cap=10, clock=lambda: date(2026, 11, 3))
    assert reopened.last_request_at("gemini") == 1000.0

    tomorrow = DailyUsageTracker(path, request_cap=10, clock=lambda: date(2026, 11, 4))
    assert tomorrow.last_request_at("gemini") == 0.0


def test_legacy_request_count_schema_is_migrated(tmp_path: Path) -> None:
    """The file used to store `provider: <int>`; old caches must still be readable."""
    path = tmp_path / "requests.json"
    path.write_text(
        json.dumps(
            {
                "date": date(2026, 11, 3).isoformat(),
                "providers": {"gemini": 17, "groq": 3},
                "blocked": ["gemini"],
            }
        ),
        encoding="utf-8",
    )

    tracker = DailyUsageTracker(
        path, request_cap=200, clock=lambda: date(2026, 11, 3), timestamp=lambda: 55.0
    )

    assert tracker.usage("gemini").requests == 17
    assert tracker.usage("gemini").total_tokens == 0
    assert tracker.usage("gemini").last_request_at == 0.0
    assert tracker.is_blocked("gemini")
    assert tracker.usage("groq").requests == 3

    tracker.record_tokens("groq", 10, 5)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["providers"]["groq"]["models"]["*"] == {
        "requests": 3,
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "last_request_at": 0.0,
        "minute_start": 0.0,
        "minute_tokens": 0,
    }


def test_counters_are_keyed_by_provider_and_model(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, request_cap=2)

    tracker.reserve_request("gemini", "model-a")
    tracker.reserve_request("gemini", "model-a")
    tracker.reserve_request("gemini", "model-b")

    assert tracker.usage("gemini", "model-a").requests == 2
    assert tracker.usage("gemini", "model-b").requests == 1
    # the provider total aggregates the models
    assert tracker.usage("gemini").requests == 3
    # the cap applies per model, so switching models does not inherit spend
    assert tracker.remaining_requests("gemini", "model-b") == 1
    with pytest.raises(DailyCapExceeded):
        tracker.reserve_request("gemini", "model-a")


def test_tokens_are_keyed_by_model(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, token_cap=1_000)

    tracker.record_tokens("gemini", 100, 20, model="model-a")
    tracker.record_tokens("gemini", 7, 3, model="model-b")

    assert tracker.usage("gemini", "model-a").total_tokens == 120
    assert tracker.usage("gemini", "model-b").total_tokens == 10
    assert tracker.usage("gemini").total_tokens == 130
    assert tracker.remaining_tokens("gemini", "model-a") == 880


def test_daily_quota_is_blocked_per_model(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, request_cap=200)
    tracker.mark_exhausted("gemini", "model-a")

    assert tracker.is_blocked("gemini", "model-a")
    assert tracker.is_blocked("gemini")  # provider-level check sees any model
    assert not tracker.is_blocked("gemini", "model-b")
    with pytest.raises(DailyCapExceeded, match="daily quota"):
        tracker.reserve_request("gemini", "model-a")

    tracker.reserve_request("gemini", "model-b")


def test_minute_window_records_tokens_and_expires(tmp_path: Path) -> None:
    now = {"value": 100.0}
    tracker = tracker_at(tmp_path, timestamp=lambda: now["value"])

    assert tracker.minute_usage("gemini", "model-a") == (0.0, 0)

    tracker.record_minute_tokens("gemini", 500, model="model-a")
    assert tracker.minute_usage("gemini", "model-a") == (100.0, 500)

    tracker.record_minute_tokens("gemini", 200, model="model-a")
    assert tracker.minute_usage("gemini", "model-a") == (100.0, 700)

    # a different model has its own window
    assert tracker.minute_usage("gemini", "model-b") == (0.0, 0)

    now["value"] = 160.0  # exactly 60s later: the window has expired
    assert tracker.minute_usage("gemini", "model-a") == (0.0, 0)

    tracker.record_minute_tokens("gemini", 50, model="model-a")
    assert tracker.minute_usage("gemini", "model-a") == (160.0, 50)


def test_legacy_provider_totals_are_adopted_by_the_first_model(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    path.write_text(
        json.dumps(
            {
                "date": date(2026, 11, 3).isoformat(),
                "providers": {"groq": 3},
                "blocked": [],
            }
        ),
        encoding="utf-8",
    )
    tracker = DailyUsageTracker(path, request_cap=200, clock=lambda: date(2026, 11, 3))

    tracker.record_tokens("groq", 10, 5, model="model-a")

    assert tracker.usage("groq", "model-a").requests == 3
    assert tracker.usage("groq").requests == 3  # not double counted
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert list(saved["providers"]["groq"]["models"]) == ["model-a"]
