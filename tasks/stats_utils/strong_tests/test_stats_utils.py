# HELD-OUT-STRONG-TEST

import pytest

from stats_utils import mean, stdev


def test_mean_keeps_the_fraction() -> None:
    assert mean([1, 2]) == 1.5


def test_mean_of_whole_numbers() -> None:
    assert mean([2, 4, 6]) == 4


def test_mean_of_floats() -> None:
    assert mean([0.5, 1.5]) == 1


def test_stdev_of_the_classic_dataset() -> None:
    assert stdev([2, 4, 4, 4, 5, 5, 7, 9]) == pytest.approx(2.0)


def test_stdev_of_a_constant_list_is_zero() -> None:
    assert stdev([3, 3, 3]) == pytest.approx(0.0)


def test_stdev_of_two_values() -> None:
    assert stdev([1, 3]) == pytest.approx(1.0)


def test_mean_feeds_stdev() -> None:
    assert stdev([1, 2, 3, 4]) == pytest.approx(1.118033988749895)
        

# --- strong-only checks (held out) ---

def test_mean_and_stdev_of_a_single_value() -> None:
    assert mean([5]) == 5
    assert stdev([5]) == 0


def test_stdev_is_non_negative() -> None:
    assert stdev([-2, -1, 0, 1, 2]) >= 0
