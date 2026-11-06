import pytest

from roman import to_roman


def test_one() -> None:
    assert to_roman(1) == "I"


def test_five() -> None:
    assert to_roman(5) == "V"


def test_ten() -> None:
    assert to_roman(10) == "X"


def test_four_uses_subtraction() -> None:
    assert to_roman(4) == "IV"


def test_nine_uses_subtraction() -> None:
    assert to_roman(9) == "IX"


def test_two_thousand_twenty_four() -> None:
    assert to_roman(2024) == "MMXXIV"
