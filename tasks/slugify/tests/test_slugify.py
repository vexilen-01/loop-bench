from slugify import slugify


def test_words_are_lowercased_and_joined() -> None:
    assert slugify("Hello World") == "hello-world"


def test_punctuation_collapses_into_one_dash() -> None:
    assert slugify("Hello,   World!") == "hello-world"


def test_leading_and_trailing_punctuation_is_dropped() -> None:
    assert slugify("  --Hello World--  ") == "hello-world"


def test_digits_are_kept() -> None:
    assert slugify("Python 3.14") == "python-3-14"


def test_empty_text_becomes_an_empty_slug() -> None:
    assert slugify("!!!") == ""
        