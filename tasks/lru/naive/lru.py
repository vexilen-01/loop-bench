class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self._data = {}
        self._order = []

    def get(self, key):
        return self._data.get(key)

    def put(self, key, value):
        if key not in self._data:
            if len(self._data) >= self.capacity:
                oldest = self._order.pop(0)
                del self._data[oldest]
            self._order.append(key)
        self._data[key] = value
