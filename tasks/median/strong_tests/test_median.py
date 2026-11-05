# HELD-OUT-STRONG-TEST

import pytest

from median import median


def test_odd_length_returns_the_middle_value() -> None:
    assert median([3, 1, 2]) == 2


def test_even_length_averages_the_two_middle_values() -> None:
    assert median([4, 1, 3, 2]) == 2.5


def test_unsorted_input_is_sorted_first() -> None:
    assert median([9, 1, 5]) == 5


def test_single_value() -> None:
    assert median([7]) == 7


def test_two_values() -> None:
    assert median([10, 2]) == 6


def test_floats_are_preserved() -> None:
    assert median([0.5, 1.5, 2.0, 3.0]) == 1.75


def test_empty_input_is_rejected() -> None:
    with pytest.raises(ValueError):
        median([])
        

# --- strong-only checks (held out) ---

import random
import statistics


def test_even_length_with_equal_middles() -> None:
    assert median([1, 1, 2, 2]) == 1.5


def test_negative_values_are_sorted_correctly() -> None:
    assert median([-3, -1, -2]) == -2


def test_random_samples_match_the_standard_library() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(-10, 11) for _ in range(rng.randrange(1, 12))]
        assert median(values) == statistics.median(values)
