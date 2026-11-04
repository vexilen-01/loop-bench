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
        