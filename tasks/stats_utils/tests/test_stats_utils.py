import pytest

from stats_utils import mean, stdev


def test_mean_keeps_the_fraction() -> None:
    assert mean([1, 2]) == 1.5


def test_mean_of_whole_numbers() -> None:
    assert mean([2, 4, 6]) == 4


def test_mean_of_floats() -> None:
    assert mean([0.5, 1.5]) == 1


def test_stdev_of_a_constant_list_is_zero() -> None:
    assert stdev([3, 3, 3]) == pytest.approx(0.0)
