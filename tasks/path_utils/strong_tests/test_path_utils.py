# HELD-OUT-STRONG-TEST

from path_utils import normalize


def test_collapses_duplicate_slashes() -> None:
    assert normalize("a//b") == "a/b"


def test_drops_dot_segments() -> None:
    assert normalize("./a/./b") == "a/b"


def test_keeps_a_leading_slash() -> None:
    assert normalize("/a/b") == "/a/b"


def test_keeps_a_leading_slash_with_duplicates() -> None:
    assert normalize("//a//b") == "/a/b"


def test_root_stays_root() -> None:
    assert normalize("/") == "/"


def test_empty_path_stays_empty() -> None:
    assert normalize("") == ""


def test_plain_name_is_unchanged() -> None:
    assert normalize("a/b/c") == "a/b/c"


def test_trailing_slash_is_dropped() -> None:
    assert normalize("a/b/") == "a/b"
        

# --- strong-only checks (held out) ---

def test_path_with_only_dots() -> None:
    assert normalize(".") == ""


def test_leading_dot_segment_with_slash() -> None:
    assert normalize("/./a") == "/a"
