import pytest

from median import median


def test_odd_length_returns_the_middle_value() -> None:
    assert median([3, 1, 2]) == 2


def test_unsorted_input_is_sorted_first() -> None:
    assert median([9, 1, 5]) == 5


def test_single_value() -> None:
    assert median([7]) == 7


def test_two_values() -> None:
    assert median([10, 2]) == 6


def test_empty_input_is_rejected() -> None:
    with pytest.raises(ValueError):
        median([])
        
