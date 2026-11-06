# HELD-OUT-STRONG-TEST

import pytest

from phone import normalize_phone


def test_ten_digits() -> None:
    assert normalize_phone("5551234567") == "(555) 123-4567"


def test_dashes_are_ignored() -> None:
    assert normalize_phone("555-123-4567") == "(555) 123-4567"


def test_spaces_and_parentheses_are_ignored() -> None:
    assert normalize_phone("(555) 123 4567") == "(555) 123-4567"


def test_short_number_is_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("123")


def test_country_code_one_is_dropped() -> None:
    assert normalize_phone("1-555-123-4567") == "(555) 123-4567"


def test_plus_one_country_code_is_dropped() -> None:
    assert normalize_phone("+1 (555) 123-4567") == "(555) 123-4567"


def test_eleven_digits_without_one_are_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("25551234567")


def test_twelve_digits_are_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("123456789012")

# --- strong-only checks (held out) ---

def test_dots_are_ignored() -> None:
    assert normalize_phone("555.123.4567") == "(555) 123-4567"


def test_empty_is_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("")
