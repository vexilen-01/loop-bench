# HELD-OUT-STRONG-TEST

import pytest

from inventory import Inventory


def test_add_accumulates() -> None:
    stock = Inventory()
    stock.add("apple", 2)
    stock.add("apple", 3)

    assert stock.stock("apple") == 5


def test_remove_subtracts() -> None:
    stock = Inventory()
    stock.add("apple", 5)

    assert stock.remove("apple", 2) == 3
    assert stock.stock("apple") == 3


def test_remove_can_empty_the_item() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    assert stock.remove("apple", 2) == 0


def test_remove_too_much_raises_and_keeps_the_stock() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    with pytest.raises(ValueError):
        stock.remove("apple", 5)

    assert stock.stock("apple") == 2


def test_remove_unknown_item_raises() -> None:
    with pytest.raises(ValueError):
        Inventory().remove("pear", 1)


def test_unknown_item_has_no_stock() -> None:
    assert Inventory().stock("pear") == 0


def test_items_are_independent() -> None:
    stock = Inventory()
    stock.add("apple", 2)
    stock.add("pear", 7)

    assert (stock.stock("apple"), stock.stock("pear")) == (2, 7)
        

# --- strong-only checks (held out) ---

def test_add_returns_the_new_total() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    assert stock.add("apple", 3) == 5


def test_remove_exactly_available_is_allowed() -> None:
    stock = Inventory()
    stock.add("apple", 4)

    assert stock.remove("apple", 4) == 0
