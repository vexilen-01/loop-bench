import pytest

from brackets import is_balanced


def test_empty_is_balanced() -> None:
    assert is_balanced("") is True


def test_simple_pair() -> None:
    assert is_balanced("()") is True


def test_nested_pairs() -> None:
    assert is_balanced("([]{})") is True


def test_mismatched_pair_is_unbalanced() -> None:
    assert is_balanced("([)]") is False


def test_unopened_closing_is_unbalanced() -> None:
    assert is_balanced(")") is False
