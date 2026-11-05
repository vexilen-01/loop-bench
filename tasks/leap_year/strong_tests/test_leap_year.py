# HELD-OUT-STRONG-TEST

from leap_year import is_leap_year


def test_ordinary_leap_year() -> None:
    assert is_leap_year(2024) is True


def test_ordinary_common_year() -> None:
    assert is_leap_year(2023) is False


def test_century_that_is_not_a_leap_year() -> None:
    assert is_leap_year(1900) is False


def test_century_that_is_a_leap_year() -> None:
    assert is_leap_year(2000) is True


def test_recent_year() -> None:
    assert is_leap_year(2026) is False


def test_year_zero() -> None:
    assert is_leap_year(0) is True
        

# --- strong-only checks (held out) ---

def test_2100_is_not_a_leap_year() -> None:
    assert is_leap_year(2100) is False


def test_2400_is_a_leap_year() -> None:
    assert is_leap_year(2400) is True
