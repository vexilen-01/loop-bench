# HELD-OUT-STRONG-TEST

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
        

# --- strong-only checks (held out) ---

def test_underscores_become_dashes() -> None:
    assert slugify("a_b c") == "a-b-c"


def test_multiple_spaces_and_punctuation_together() -> None:
    assert slugify("A  ...  B") == "a-b"
