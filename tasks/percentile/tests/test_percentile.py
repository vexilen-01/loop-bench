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
        