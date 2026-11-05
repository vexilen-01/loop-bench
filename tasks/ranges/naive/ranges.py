def merge_ranges(numbers):
    if not numbers:
        return []
    ordered = sorted(set(numbers))
    ranges = []
    start = previous = ordered[0]
    for number in ordered[1:]:
        if number == previous + 1:
            previous = number
            continue
        ranges.append((start, previous))
        start = previous = number
    ranges.append((start, previous))
    return ranges


def format_ranges(numbers):
    return ",".join(f"{start}-{end}" for start, end in merge_ranges(numbers))
