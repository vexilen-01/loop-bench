# HELD-OUT-STRONG-TEST

from int_list import parse_ints


def test_simple_list() -> None:
    assert parse_ints("1,2,3") == [1, 2, 3]


def test_spaces_are_ignored() -> None:
    assert parse_ints(" 4 , 5 ") == [4, 5]


def test_empty_fields_are_skipped() -> None:
    assert parse_ints("1,,2") == [1, 2]


def test_trailing_comma_is_skipped() -> None:
    assert parse_ints("1,2,") == [1, 2]


def test_empty_string() -> None:
    assert parse_ints("") == []


def test_only_commas() -> None:
    assert parse_ints(" , , ") == []


def test_negative_numbers() -> None:
    assert parse_ints("-1, -2") == [-1, -2]
        

# --- strong-only checks (held out) ---

def test_mixed_empty_and_spaced_fields() -> None:
    assert parse_ints(" 1 ,, 2 ,") == [1, 2]


def test_large_numbers() -> None:
    assert parse_ints("1000000,-2000000") == [1000000, -2000000]
