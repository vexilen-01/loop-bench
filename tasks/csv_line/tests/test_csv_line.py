import pytest

from csv_line import parse_csv_line


def test_plain_fields() -> None:
    assert parse_csv_line("a,b,c") == ["a", "b", "c"]


def test_quoted_comma_stays_in_the_field() -> None:
    assert parse_csv_line('"a,b",c') == ["a,b", "c"]


def test_quotes_are_removed() -> None:
    assert parse_csv_line('"hello",world') == ["hello", "world"]


def test_blank_line_is_one_empty_field() -> None:
    assert parse_csv_line("") == [""]
