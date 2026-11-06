# HELD-OUT-STRONG-TEST

import pytest

from duration import format_duration


def test_zero_is_zero_seconds() -> None:
    assert format_duration(0) == "0s"


def test_seconds_only() -> None:
    assert format_duration(5) == "5s"


def test_fifty_nine_seconds() -> None:
    assert format_duration(59) == "59s"


def test_minutes_and_seconds() -> None:
    assert format_duration(65) == "1m 5s"


def test_hours_minutes_and_seconds() -> None:
    assert format_duration(3661) == "1h 1m 1s"


def test_negative_is_rejected() -> None:
    with pytest.raises(ValueError):
        format_duration(-1)


def test_exact_hour() -> None:
    assert format_duration(3600) == "1h"


def test_two_hours_two_minutes_two_seconds() -> None:
    assert format_duration(7322) == "2h 2m 2s"

# --- strong-only checks (held out) ---

def test_exact_minute() -> None:
    assert format_duration(60) == "1m"


def test_negative_one_hundred_is_rejected() -> None:
    with pytest.raises(ValueError):
        format_duration(-100)
