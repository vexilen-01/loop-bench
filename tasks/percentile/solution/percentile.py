import math


def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    if percent <= 0:
        return ordered[0]
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]
