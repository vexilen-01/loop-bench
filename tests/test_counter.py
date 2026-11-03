from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from src.llm import DailyCapExceeded, DailyRequestCounter


def test_counter_starts_empty(tmp_path: Path) -> None:
    counter = DailyRequestCounter(tmp_path / "requests.json", cap=3)

    assert counter.used("gemini") == 0
    assert counter.remaining("gemini") == 3


def test_reserve_increments_and_persists(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    counter = DailyRequestCounter(path, cap=3, clock=lambda: date(2026, 11, 3))

    assert counter.reserve("gemini") == 1
    assert counter.reserve("gemini") == 2
    assert path.exists()

    reopened = DailyRequestCounter(path, cap=3, clock=lambda: date(2026, 11, 3))
    assert reopened.used("gemini") == 2
    assert reopened.remaining("gemini") == 1


def test_counter_is_per_provider(tmp_path: Path) -> None:
    counter = DailyRequestCounter(tmp_path / "requests.json", cap=2)

    counter.reserve("gemini")
    counter.reserve("gemini")

    assert counter.remaining("gemini") == 0
    assert counter.remaining("groq") == 2
    with pytest.raises(DailyCapExceeded):
        counter.reserve("gemini")


def test_cap_is_enforced(tmp_path: Path) -> None:
    counter = DailyRequestCounter(tmp_path / "requests.json", cap=1)
    counter.reserve("gemini")

    with pytest.raises(DailyCapExceeded, match="1/1"):
        counter.reserve("gemini")


def test_counter_resets_on_a_new_day(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    today = DailyRequestCounter(path, cap=2, clock=lambda: date(2026, 11, 3))
    today.reserve("gemini")
    today.reserve("gemini")

    tomorrow = DailyRequestCounter(path, cap=2, clock=lambda: date(2026, 11, 4))

    assert tomorrow.used("gemini") == 0
    assert tomorrow.remaining("gemini") == 2


def test_corrupt_state_file_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    path.write_text("{not json", encoding="utf-8")

    counter = DailyRequestCounter(path, cap=2)

    assert counter.used("gemini") == 0
    assert counter.reserve("gemini") == 1


def test_each_provider_has_its_own_counter_and_cap(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    gemini = DailyRequestCounter(path, cap=20)
    groq = DailyRequestCounter(path, cap=200)

    for _ in range(20):
        gemini.reserve("gemini")
    with pytest.raises(DailyCapExceeded):
        gemini.reserve("gemini")

    assert groq.remaining("groq") == 200
    assert groq.reserve("groq") == 1
    assert gemini.used("gemini") == 20
    assert groq.used("groq") == 1


def test_mark_exhausted_blocks_further_requests_for_the_day(tmp_path: Path) -> None:
    path = tmp_path / "requests.json"
    counter = DailyRequestCounter(path, cap=200, clock=lambda: date(2026, 11, 3))
    counter.mark_exhausted("gemini")

    assert counter.is_blocked("gemini")
    assert not counter.is_blocked("groq")
    with pytest.raises(DailyCapExceeded, match="daily quota"):
        counter.reserve("gemini")

    reopened = DailyRequestCounter(path, cap=200, clock=lambda: date(2026, 11, 3))
    assert reopened.is_blocked("gemini")

    tomorrow = DailyRequestCounter(path, cap=200, clock=lambda: date(2026, 11, 4))
    assert not tomorrow.is_blocked("gemini")
    assert tomorrow.reserve("gemini") == 1
