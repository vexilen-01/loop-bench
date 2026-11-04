class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, name, quantity):
        self._items[name] = self._items.get(name, 0) + quantity
        return self._items[name]

    def remove(self, name, quantity):
        available = self._items.get(name, 0)
        if quantity > available:
            raise ValueError(f"not enough {name}: {quantity} > {available}")
        self._items[name] = available - quantity
        return self._items[name]

    def stock(self, name):
        return self._items.get(name, 0)
