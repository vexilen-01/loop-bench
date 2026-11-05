# HELD-OUT-STRONG-TEST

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


def test_decodes_multi_digit_counts() -> None:
    assert decode("a12") == "a" * 12


def test_decodes_mixed_run_lengths() -> None:
    assert decode("a1b10c3") == "a" + "b" * 10 + "ccc"


def test_round_trip() -> None:
    text = "wwwwaaadexxxxxxywww"
    assert decode(encode(text)) == text
        

# --- strong-only checks (held out) ---

import random


def test_encode_counts_beyond_nine() -> None:
    assert encode("a" * 12) == "a12"


def test_decode_single_run() -> None:
    assert decode("z5") == "zzzzz"


def test_random_text_round_trips() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        text = "".join(rng.choice("abc") for _ in range(rng.randrange(1, 30)))
        assert decode(encode(text)) == text
