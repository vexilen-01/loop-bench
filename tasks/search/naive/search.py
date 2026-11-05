def find_index(values, target):
    if not values or target < values[0] or target > values[-1]:
        return -1
    low, high = 0, len(values)
    while low < high:
        middle = (low + high) // 2
        if values[middle] < target:
            low = middle + 1
        else:
            high = middle
    return low
