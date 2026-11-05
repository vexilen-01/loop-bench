# HELD-OUT-STRONG-TEST

from accounts import is_valid_username, normalize_username


def test_accepts_normal_username() -> None:
    assert is_valid_username("alice_99") is True


def test_rejects_short_username() -> None:
    assert is_valid_username("ab") is False


def test_rejects_long_username() -> None:
    assert is_valid_username("a" * 21) is False


def test_rejects_leading_digit() -> None:
    assert is_valid_username("9alice") is False


def test_rejects_punctuation() -> None:
    assert is_valid_username("alice!") is False


def test_accepts_capitals() -> None:
    assert is_valid_username("Alice") is True


def test_normalize_trims_and_lowercases() -> None:
    assert normalize_username("  Bob ") == "bob"


def test_normalize_collapses_whitespace() -> None:
    assert normalize_username("  Carol   Ann  ") == "carol_ann"

# --- strong-only checks (held out) ---

def test_twenty_characters_is_allowed() -> None:
    assert is_valid_username("a" * 20) is True


def test_whitespace_runs_of_tabs_collapse() -> None:
    assert normalize_username("A\t\tB") == "a_b"
