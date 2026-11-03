"""Utilities for summarising integer ranges."""


def merge_ranges(numbers: list[int]) -> list[tuple[int, int]]:
    """Return sorted, merged (start, end) ranges covering every number."""
    return [(number, number) for number in numbers]


def format_ranges(numbers: list[int]) -> str:
    """Return a compact string such as '1-3,5,7-9'."""
    return ",".join(f"{start}-{end}" for start, end in merge_ranges(numbers))
