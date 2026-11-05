# HELD-OUT-STRONG-TEST

import pytest

from clamp import clamp


def test_value_inside_the_range_is_returned() -> None:
    assert clamp(5, 0, 10) == 5


def test_value_below_the_range_is_raised() -> None:
    assert clamp(-3, 0, 10) == 0


def test_value_above_the_range_is_lowered() -> None:
    assert clamp(42, 0, 10) == 10


def test_boundaries_are_inclusive() -> None:
    assert clamp(0, 0, 10) == 0
    assert clamp(10, 0, 10) == 10


def test_negative_ranges_work() -> None:
    assert clamp(-8, -5, -1) == -5


def test_floats_work() -> None:
    assert clamp(1.5, 0.0, 1.0) == 1.0


def test_inverted_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        clamp(1, 10, 0)
        

# --- strong-only checks (held out) ---

def test_equal_bounds_pin_the_value() -> None:
    assert clamp(5, 2, 2) == 2


def test_very_large_values_stay_in_range() -> None:
    assert clamp(10**9, -10, 10) == 10
