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
