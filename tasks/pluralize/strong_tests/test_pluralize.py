# HELD-OUT-STRONG-TEST

from pluralize import pluralize


def test_one_is_singular() -> None:
    assert pluralize(1, "item") == "1 item"


def test_zero_is_plural() -> None:
    assert pluralize(0, "item") == "0 items"


def test_several_are_plural() -> None:
    assert pluralize(7, "item") == "7 items"


def test_negative_counts_are_plural() -> None:
    assert pluralize(-2, "error") == "-2 errors"


def test_word_is_not_changed() -> None:
    assert pluralize(2, "box") == "2 boxs"
        

# --- strong-only checks (held out) ---

def test_two_is_plural() -> None:
    assert pluralize(2, "item") == "2 items"


def test_large_counts_are_plural() -> None:
    assert pluralize(1000, "row") == "1000 rows"
