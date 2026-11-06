# HELD-OUT-STRONG-TEST

import pytest

from query import parse_query


def test_simple_pairs() -> None:
    assert parse_query("a=1&b=2") == {"a": ["1"], "b": ["2"]}


def test_repeated_key_keeps_every_value() -> None:
    assert parse_query("a=1&a=2") == {"a": ["1", "2"]}


def test_empty_string_is_an_empty_mapping() -> None:
    assert parse_query("") == {}


def test_empty_segments_are_skipped() -> None:
    assert parse_query("a=1&&b=2&") == {"a": ["1"], "b": ["2"]}


def test_plus_is_decoded_as_a_space() -> None:
    assert parse_query("q=hello+world") == {"q": ["hello world"]}


def test_percent_escapes_are_decoded() -> None:
    assert parse_query("q=a%26b") == {"q": ["a&b"]}


def test_missing_equals_sign_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_query("a=1&broken")


def test_key_is_decoded() -> None:
    assert parse_query("a%20b=1") == {"a b": ["1"]}

# --- strong-only checks (held out) ---

def test_equals_sign_in_value_is_kept() -> None:
    assert parse_query("token=a=b") == {"token": ["a=b"]}


def test_repeated_key_order_is_preserved() -> None:
    assert parse_query("a=3&b=1&a=2") == {"a": ["3", "2"], "b": ["1"]}
