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
