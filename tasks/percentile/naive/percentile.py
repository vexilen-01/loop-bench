import math


def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]
