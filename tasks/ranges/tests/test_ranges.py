from ranges import format_ranges, merge_ranges


def test_merges_consecutive_numbers() -> None:
    assert merge_ranges([1, 2, 3, 5, 6, 8]) == [(1, 3), (5, 6), (8, 8)]


def test_sorts_before_merging() -> None:
    assert merge_ranges([3, 1, 2]) == [(1, 3)]


def test_ignores_duplicates() -> None:
    assert merge_ranges([5, 5, 6]) == [(5, 6)]


def test_empty_input() -> None:
    assert merge_ranges([]) == []
    assert format_ranges([]) == ""


def test_formats_ranges() -> None:
    assert format_ranges([1, 2, 3, 5]) == "1-3,5"


def test_formats_single_number() -> None:
    assert format_ranges([7]) == "7"
