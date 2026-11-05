# HELD-OUT-STRONG-TEST

import pytest

from percentile import percentile


def test_median_of_an_even_sample() -> None:
    assert percentile([1, 2, 3, 4], 50) == 2


def test_lower_quartile() -> None:
    assert percentile([4, 1, 3, 2], 25) == 1


def test_ninetieth_percentile() -> None:
    assert percentile(list(range(1, 11)), 90) == 9


def test_hundredth_percentile_is_the_maximum() -> None:
    assert percentile([5, 1, 9, 3], 100) == 9


def test_zeroth_percentile_is_the_minimum() -> None:
    assert percentile([5, 1, 9, 3], 0) == 1


def test_input_does_not_need_to_be_sorted() -> None:
    assert percentile([9, 1, 5, 3, 7], 60) == 5


def test_single_value_sample() -> None:
    assert percentile([42], 50) == 42


def test_empty_sample_is_rejected() -> None:
    with pytest.raises(ValueError):
        percentile([], 50)
        

# --- strong-only checks (held out) ---

import math
import random


def _reference_percentile(values, percent):
    ordered = sorted(values)
    if percent <= 0:
        return ordered[0]
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]


def test_twenty_five_percent_of_five_values() -> None:
    assert percentile([10, 20, 30, 40, 50], 25) == 20


def test_high_percentile_never_exceeds_the_maximum() -> None:
    assert percentile([1, 2, 3], 99) == 3


def test_random_samples_match_the_reference_rule() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(0, 100) for _ in range(rng.randrange(1, 12))]
        percent = rng.choice([0, 10, 25, 50, 90, 100])
        assert percentile(values, percent) == _reference_percentile(values, percent)
