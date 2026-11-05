from overlap import overlaps


def test_interiors_overlap() -> None:
    assert overlaps(1, 5, 3, 7) is True


def test_disjoint_intervals_do_not_overlap() -> None:
    assert overlaps(1, 2, 3, 4) is False


def test_identical_intervals_overlap() -> None:
    assert overlaps(2, 4, 2, 4) is True


def test_one_interval_inside_another() -> None:
    assert overlaps(0, 10, 4, 5) is True


def test_single_point_at_an_endpoint_overlaps() -> None:
    assert overlaps(1, 1, 1, 3) is True


def test_single_point_outside_does_not_overlap() -> None:
    assert overlaps(5, 5, 1, 3) is False
        
