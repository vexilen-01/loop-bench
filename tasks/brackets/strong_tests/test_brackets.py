# HELD-OUT-STRONG-TEST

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


def test_brackets_inside_double_quotes_are_literal() -> None:
    assert is_balanced('"("') is True


def test_brackets_inside_single_quotes_are_literal() -> None:
    assert is_balanced("'[(]'") is True


def test_unterminated_quote_is_rejected() -> None:
    with pytest.raises(ValueError):
        is_balanced('"(')


def test_text_outside_quotes_is_still_checked() -> None:
    assert is_balanced('"(" )') is False

# --- strong-only checks (held out) ---

def test_an_unclosed_bracket_after_a_quote_is_unbalanced() -> None:
    assert is_balanced('(")"') is False


def test_an_empty_quote_is_ignored() -> None:
    assert is_balanced('""') is True
