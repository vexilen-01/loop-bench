# HELD-OUT-STRONG-TEST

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
        

# --- strong-only checks (held out) ---

import random


def test_tuples_are_deduplicated_by_value() -> None:
    assert dedupe([(1, 2), (1, 2), (3, 4)]) == [(1, 2), (3, 4)]


def test_result_is_a_new_list() -> None:
    source = [1, 1, 2]
    result = dedupe(source)
    result.append(3)

    assert source == [1, 1, 2]


def test_random_lists_keep_first_occurrence_order() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(5) for _ in range(12)]
        expected = []
        for value in values:
            if value not in expected:
                expected.append(value)
        assert dedupe(values) == expected
