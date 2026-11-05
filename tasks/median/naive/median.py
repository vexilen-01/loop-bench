def median(values):
    if not values:
        raise ValueError("median of an empty list")
    ordered = sorted(values)
    if len(ordered) == 2:
        return sum(ordered) / 2
    return ordered[len(ordered) // 2]
