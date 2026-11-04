class Recent:
    def __init__(self, capacity, items=None):
        self.capacity = capacity
        self._items = list(items) if items else []

    def push(self, value):
        self._items.append(value)
        if len(self._items) > self.capacity:
            self._items.pop(0)

    def items(self):
        return list(self._items)
