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


def test_unknown_item_has_no_stock() -> None:
    assert Inventory().stock("pear") == 0


def test_items_are_independent() -> None:
    stock = Inventory()
    stock.add("apple", 2)
    stock.add("pear", 7)

    assert (stock.stock("apple"), stock.stock("pear")) == (2, 7)
        
