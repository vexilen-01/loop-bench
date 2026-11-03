"""Utilities for summarising integer ranges."""


def merge_ranges(numbers: list[int]) -> list[tuple[int, int]]:
    """Return sorted, merged (start, end) ranges covering every number."""
    if not numbers:
        return []

    ordered = sorted(set(numbers))
    ranges: list[tuple[int, int]] = []
    start = previous = ordered[0]

    for number in ordered[1:]:
        if number == previous + 1:
            previous = number
            continue
        ranges.append((start, previous))
        start = previous = number

    ranges.append((start, previous))
    return ranges


def format_ranges(numbers: list[int]) -> str:
    """Return a compact string such as '1-3,5,7-9'."""
    return ",".join(
        str(start) if start == end else f"{start}-{end}"
        for start, end in merge_ranges(numbers)
    )
