# HELD-OUT-STRONG-TEST

from vowels import count_vowels


def test_lowercase_vowels() -> None:
    assert count_vowels("banana") == 3


def test_uppercase_vowels() -> None:
    assert count_vowels("BANANA") == 3


def test_mixed_case() -> None:
    assert count_vowels("Hello World") == 3


def test_no_vowels() -> None:
    assert count_vowels("rhythm") == 0


def test_y_is_not_a_vowel() -> None:
    assert count_vowels("gym") == 0


def test_empty_string() -> None:
    assert count_vowels("") == 0
        

# --- strong-only checks (held out) ---

def test_vowels_with_punctuation_and_spaces() -> None:
    assert count_vowels("A e, I!") == 3


def test_non_ascii_text_is_counted_without_crashing() -> None:
    assert count_vowels("café") == 1
