# HELD-OUT-STRONG-TEST

from rounding import round_half_away


def test_rounds_down_below_a_half() -> None:
    assert round_half_away(2.4) == 2


def test_rounds_up_above_a_half() -> None:
    assert round_half_away(2.6) == 3


def test_positive_half_rounds_up() -> None:
    assert round_half_away(0.5) == 1


def test_positive_half_rounds_up_at_larger_values() -> None:
    assert round_half_away(2.5) == 3


def test_negative_half_rounds_down() -> None:
    assert round_half_away(-0.5) == -1


def test_negative_half_rounds_down_at_larger_values() -> None:
    assert round_half_away(-2.5) == -3


def test_negative_values_below_a_half_round_toward_zero() -> None:
    assert round_half_away(-1.4) == -1


def test_integers_are_unchanged() -> None:
    assert round_half_away(7) == 7
    assert round_half_away(-7) == -7
        

# --- strong-only checks (held out) ---

import random


def test_large_positive_half() -> None:
    assert round_half_away(101.5) == 102


def test_large_negative_half() -> None:
    assert round_half_away(-101.5) == -102


def test_random_halves_round_away_from_zero() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        whole = rng.randrange(-100, 101)
        value = whole + 0.5
        expected = whole + 1 if value > 0 else whole
        assert round_half_away(value) == expected
