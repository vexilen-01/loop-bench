class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, name, quantity):
        self._items[name] = self._items.get(name, 0) + quantity
        return self._items[name]

    def remove(self, name, quantity):
        self._items[name] = self._items.get(name, 0) - quantity
        return self._items[name]

    def stock(self, name):
        return self._items.get(name, 0)
