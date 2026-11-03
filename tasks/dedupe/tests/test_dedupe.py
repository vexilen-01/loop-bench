from dedupe import dedupe


def test_keeps_the_first_occurrence_order() -> None:
    assert dedupe([3, 1, 3, 2, 1]) == [3, 1, 2]


def test_removes_all_duplicates() -> None:
    assert dedupe(["b", "a", "b", "a", "b"]) == ["b", "a"]


def test_list_without_duplicates_is_unchanged() -> None:
    assert dedupe([1, 2, 3]) == [1, 2, 3]


def test_empty_list() -> None:
    assert dedupe([]) == []


def test_mixed_truthy_and_falsy_values() -> None:
    assert dedupe([0, 1, 0, None, None, 2]) == [0, 1, None, 2]
        