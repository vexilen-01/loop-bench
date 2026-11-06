# HELD-OUT-STRONG-TEST

import pytest

from lru import LRUCache


def test_put_then_get() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)

    assert cache.get("a") == 1


def test_missing_key_is_none() -> None:
    assert LRUCache(2).get("missing") is None


def test_update_existing_key() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("a", 2)

    assert cache.get("a") == 2


def test_capacity_one_keeps_only_the_newest() -> None:
    cache = LRUCache(1)
    cache.put("a", 1)
    cache.put("b", 2)

    assert cache.get("a") is None
    assert cache.get("b") == 2


def test_get_marks_a_key_as_most_recent() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1

    cache.put("c", 3)

    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3


def test_update_marks_a_key_as_most_recent() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)

    cache.put("c", 3)

    assert cache.get("b") is None
    assert cache.get("a") == 10


def test_capacity_below_one_is_rejected() -> None:
    with pytest.raises(ValueError):
        LRUCache(0)


def test_three_keys_evict_the_least_recent() -> None:
    cache = LRUCache(3)
    for key, value in (("a", 1), ("b", 2), ("c", 3)):
        cache.put(key, value)
    assert cache.get("a") == 1

    cache.put("d", 4)

    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3
    assert cache.get("d") == 4

# --- strong-only checks (held out) ---

def test_missing_get_does_not_change_recency() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("missing") is None

    cache.put("c", 3)

    assert cache.get("a") is None
    assert cache.get("b") == 2


def test_an_evicted_key_can_be_inserted_again() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert cache.get("a") is None

    cache.put("a", 9)

    assert cache.get("b") is None
    assert cache.get("a") == 9
