# HELD-OUT-STRONG-TEST

from search import find_index


def test_finds_the_first_element() -> None:
    assert find_index([1, 3, 5, 7], 1) == 0


def test_finds_a_middle_element() -> None:
    assert find_index([1, 3, 5, 7], 5) == 2


def test_finds_the_last_element() -> None:
    assert find_index([1, 3, 5, 7], 7) == 3


def test_missing_value_between_two_elements() -> None:
    assert find_index([1, 3, 5, 7], 4) == -1


def test_missing_value_below_the_list() -> None:
    assert find_index([1, 3, 5, 7], 0) == -1


def test_missing_value_above_the_list() -> None:
    assert find_index([1, 3, 5, 7], 9) == -1


def test_empty_list() -> None:
    assert find_index([], 4) == -1


def test_duplicate_values_return_one_of_their_positions() -> None:
    assert find_index([1, 2, 2, 2, 3], 2) in (1, 2, 3)


def test_single_element_found() -> None:
    assert find_index([8], 8) == 0


def test_single_element_missing() -> None:
    assert find_index([8], 5) == -1
        

# --- strong-only checks (held out) ---

import random


def test_target_at_the_end_of_a_long_list() -> None:
    values = list(range(0, 100, 2))
    assert find_index(values, 98) == 49


def test_missing_target_in_a_long_list_is_negative_one() -> None:
    assert find_index(list(range(0, 100, 2)), 99) == -1


def test_random_sorted_lists_match_list_index() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = sorted(rng.sample(range(0, 50), rng.randrange(0, 10)))
        target = rng.randrange(0, 50)
        expected = values.index(target) if target in values else -1
        assert find_index(values, target) == expected
