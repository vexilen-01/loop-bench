import pytest

from chunk import chunk


def test_even_split() -> None:
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]


def test_last_chunk_keeps_the_remainder() -> None:
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_size_larger_than_the_input() -> None:
    assert chunk([1, 2], 10) == [[1, 2]]


def test_empty_input() -> None:
    assert chunk([], 3) == []


def test_works_with_strings() -> None:
    assert chunk("abcdefg", 3) == ["abc", "def", "g"]


def test_rejects_a_non_positive_size() -> None:
    with pytest.raises(ValueError):
        chunk([1], 0)
        