def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    index = int(len(ordered) * percent / 100)
    return ordered[index]
