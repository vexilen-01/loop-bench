# HELD-OUT-STRONG-TEST

from rgb_hex import hex_to_rgb, rgb_to_hex


def test_parses_each_channel() -> None:
    assert hex_to_rgb("#102030") == (16, 32, 48)


def test_parses_without_the_hash() -> None:
    assert hex_to_rgb("ff8000") == (255, 128, 0)


def test_parses_lowercase_letters() -> None:
    assert hex_to_rgb("#abcdef") == (171, 205, 239)


def test_formats_leading_zeros() -> None:
    assert rgb_to_hex(1, 2, 3) == "#010203"


def test_formats_black() -> None:
    assert rgb_to_hex(0, 0, 0) == "#000000"


def test_round_trip() -> None:
    assert rgb_to_hex(*hex_to_rgb("#0a0b0c")) == "#0a0b0c"
        

# --- strong-only checks (held out) ---

def test_uppercase_input_is_accepted() -> None:
    assert hex_to_rgb("#FF8000") == (255, 128, 0)


def test_gray_is_formatted_with_six_digits() -> None:
    assert rgb_to_hex(18, 52, 86) == "#123456"
