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
