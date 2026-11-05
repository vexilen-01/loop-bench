from rle import decode, encode


def test_encodes_runs() -> None:
    assert encode("aaabb") == "a3b2"


def test_encodes_single_characters() -> None:
    assert encode("abc") == "a1b1c1"


def test_encodes_the_final_run() -> None:
    assert encode("aabbb") == "a2b3"


def test_encodes_empty_text() -> None:
    assert encode("") == ""


def test_decodes_counts() -> None:
    assert decode("a3b2") == "aaabb"
