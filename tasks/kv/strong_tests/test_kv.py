# HELD-OUT-STRONG-TEST

import pytest

from kv import format_kv, parse_kv


def test_parses_pairs() -> None:
    assert parse_kv("a=1;b=2") == {"a": "1", "b": "2"}


def test_trims_keys_and_values() -> None:
    assert parse_kv(" a = 1 ; b = 2 ") == {"a": "1", "b": "2"}


def test_skips_empty_segments() -> None:
    assert parse_kv("a=1;;b=2;") == {"a": "1", "b": "2"}


def test_values_may_contain_equals_signs() -> None:
    assert parse_kv("token=a=b") == {"token": "a=b"}


def test_missing_equals_sign_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_kv("a=1;broken")


def test_formats_in_sorted_key_order() -> None:
    assert format_kv({"b": "2", "a": "1"}) == "a=1; b=2"


def test_formats_with_the_documented_separator() -> None:
    assert format_kv({"x": "9"}) == "x=9"


def test_round_trip() -> None:
    assert parse_kv(format_kv({"b": "2", "a": "1"})) == {"a": "1", "b": "2"}
        

# --- strong-only checks (held out) ---

def test_empty_value_is_preserved() -> None:
    assert parse_kv("flag=") == {"flag": ""}


def test_format_does_not_add_extra_spaces() -> None:
    assert format_kv({"a": "1", "b": "2"}) == "a=1; b=2"
