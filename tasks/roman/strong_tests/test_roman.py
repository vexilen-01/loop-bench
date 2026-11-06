# HELD-OUT-STRONG-TEST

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


def test_forty() -> None:
    assert to_roman(40) == "XL"


def test_ninety() -> None:
    assert to_roman(90) == "XC"


def test_four_hundred() -> None:
    assert to_roman(400) == "CD"


def test_nine_hundred() -> None:
    assert to_roman(900) == "CM"


def test_largest_supported_number() -> None:
    assert to_roman(3999) == "MMMCMXCIX"

# --- strong-only checks (held out) ---

def test_one_thousand_nine_hundred_ninety_four() -> None:
    assert to_roman(1994) == "MCMXCIV"


def test_out_of_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_roman(0)
    with pytest.raises(ValueError):
        to_roman(4000)
