class Recent:
    def __init__(self, capacity, items=[]):
        self.capacity = capacity
        self._items = items

    def push(self, value):
        self._items.append(value)
        if len(self._items) > self.capacity + 1:
            self._items.pop(0)

    def items(self):
        return self._items
