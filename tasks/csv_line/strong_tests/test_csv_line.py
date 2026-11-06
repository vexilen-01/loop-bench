# HELD-OUT-STRONG-TEST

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


def test_escaped_quotes_inside_a_field() -> None:
    assert parse_csv_line('"He said ""hi""",x') == ['He said "hi"', "x"]


def test_unterminated_quote_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_csv_line('"abc')


def test_trailing_comma_gives_an_empty_field() -> None:
    assert parse_csv_line("a,b,") == ["a", "b", ""]


def test_quoted_empty_field() -> None:
    assert parse_csv_line('"",b') == ["", "b"]

# --- strong-only checks (held out) ---

def test_escaped_quote_alone() -> None:
    assert parse_csv_line('""""') == ['"']


def test_single_empty_field() -> None:
    assert parse_csv_line('""') == [""]
