from tail import tail


def test_returns_the_last_n_items() -> None:
    assert tail([1, 2, 3, 4, 5], 2) == [4, 5]


def test_n_larger_than_the_sequence() -> None:
    assert tail([1, 2], 5) == [1, 2]


def test_zero_returns_nothing() -> None:
    assert tail([1, 2, 3], 0) == []


def test_negative_returns_nothing() -> None:
    assert tail([1, 2, 3], -2) == []


def test_works_with_strings() -> None:
    assert tail("abcdef", 3) == "def"


def test_empty_sequence() -> None:
    assert tail([], 3) == []
        