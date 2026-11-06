# HELD-OUT-STRONG-TEST

from initials import initials


def test_lowercase_name_is_uppercased() -> None:
    assert initials("ada lovelace") == "AL"


def test_extra_whitespace_is_ignored() -> None:
    assert initials("  Ada   Lovelace  ") == "AL"


def test_two_words() -> None:
    assert initials("grace hopper") == "GH"


def test_hyphenated_name_has_three_initials() -> None:
    assert initials("Jean-Luc Picard") == "JLP"


def test_empty_name() -> None:
    assert initials("") == ""

# --- strong-only checks (held out) ---

def test_single_name() -> None:
    assert initials("Ada") == "A"


def test_mixed_whitespace_and_hyphen() -> None:
    assert initials("  mary-jane   watson ") == "MJW"
