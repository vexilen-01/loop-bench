from initials import initials


def test_lowercase_name_is_uppercased() -> None:
    assert initials("ada lovelace") == "AL"


def test_extra_whitespace_is_ignored() -> None:
    assert initials("  Ada   Lovelace  ") == "AL"


def test_two_words() -> None:
    assert initials("grace hopper") == "GH"
