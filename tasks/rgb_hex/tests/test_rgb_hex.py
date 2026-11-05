from rgb_hex import hex_to_rgb, rgb_to_hex


def test_parses_each_channel() -> None:
    assert hex_to_rgb("#102030") == (16, 32, 48)


def test_parses_without_the_hash() -> None:
    assert hex_to_rgb("ff8000") == (255, 128, 0)


def test_parses_lowercase_letters() -> None:
    assert hex_to_rgb("#abcdef") == (171, 205, 239)
