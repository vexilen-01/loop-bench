# HELD-OUT-STRONG-TEST

from isbn10 import is_valid_isbn10


def test_valid_isbn() -> None:
    assert is_valid_isbn10("0306406152") is True


def test_wrong_check_digit_is_invalid() -> None:
    assert is_valid_isbn10("0306406153") is False


def test_hyphens_are_ignored() -> None:
    assert is_valid_isbn10("0-306-40615-2") is True


def test_spaces_are_ignored() -> None:
    assert is_valid_isbn10("0 306 40615 2") is True


def test_too_short_is_invalid() -> None:
    assert is_valid_isbn10("123") is False


def test_all_zeros_is_valid() -> None:
    assert is_valid_isbn10("0000000000") is True


def test_x_check_digit_is_valid() -> None:
    assert is_valid_isbn10("097522980X") is True


def test_x_in_the_middle_is_invalid() -> None:
    assert is_valid_isbn10("09752298X0") is False


def test_letter_is_invalid() -> None:
    assert is_valid_isbn10("030640615A") is False

# --- strong-only checks (held out) ---

def test_lowercase_x_is_invalid() -> None:
    assert is_valid_isbn10("097522980x") is False


def test_empty_is_invalid() -> None:
    assert is_valid_isbn10("") is False
