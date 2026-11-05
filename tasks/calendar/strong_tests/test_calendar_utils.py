# HELD-OUT-STRONG-TEST

from calendar_utils import days_in_month, month_name


def test_thirty_day_month() -> None:
    assert days_in_month(2026, 4) == 30


def test_thirty_one_day_month() -> None:
    assert days_in_month(2026, 1) == 31


def test_february_in_a_common_year() -> None:
    assert days_in_month(2026, 2) == 28


def test_february_in_a_leap_year() -> None:
    assert days_in_month(2024, 2) == 29


def test_february_in_a_non_leap_century() -> None:
    assert days_in_month(1900, 2) == 28


def test_february_in_a_leap_century() -> None:
    assert days_in_month(2000, 2) == 29


def test_month_names_are_one_based() -> None:
    assert month_name(1) == "January"
    assert month_name(12) == "December"


def test_summer_month_name() -> None:
    assert month_name(7) == "July"
        

# --- strong-only checks (held out) ---

def test_february_2100() -> None:
    assert days_in_month(2100, 2) == 28


def test_december_has_31_days() -> None:
    assert days_in_month(2026, 12) == 31
