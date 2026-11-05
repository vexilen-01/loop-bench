# HELD-OUT-STRONG-TEST

from overlap import overlaps


def test_interiors_overlap() -> None:
    assert overlaps(1, 5, 3, 7) is True


def test_disjoint_intervals_do_not_overlap() -> None:
    assert overlaps(1, 2, 3, 4) is False


def test_touching_at_one_point_overlaps() -> None:
    assert overlaps(2, 4, 4, 6) is True


def test_touching_on_the_other_side_overlaps() -> None:
    assert overlaps(4, 6, 2, 4) is True


def test_identical_intervals_overlap() -> None:
    assert overlaps(2, 4, 2, 4) is True


def test_one_interval_inside_another() -> None:
    assert overlaps(0, 10, 4, 5) is True


def test_single_point_inside_an_interval_overlaps() -> None:
    assert overlaps(2, 2, 1, 3) is True


def test_single_point_at_an_endpoint_overlaps() -> None:
    assert overlaps(1, 1, 1, 3) is True


def test_single_point_outside_does_not_overlap() -> None:
    assert overlaps(5, 5, 1, 3) is False
        

# --- strong-only checks (held out) ---

def test_back_to_back_zero_length_intervals_touch() -> None:
    assert overlaps(3, 3, 3, 3) is True


def test_reversed_nesting_arguments_overlap() -> None:
    assert overlaps(4, 5, 0, 10) is True
