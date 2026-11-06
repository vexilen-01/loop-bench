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
