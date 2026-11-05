"""Weak/strong suite split and the plausible-but-wrong variant for every task.

`tests/` is what the loop sees. `strong_tests/` is the held-out superset: the full
suite plus edge cases that the weak suite deliberately drops. `naive/` is a
plausible-but-wrong implementation that passes the weak suite and fails the
strong one, so the weak/strong gap is a tested property of every task.

The split is mechanical: every task names the test functions it holds out, and
the weak file is the original file minus those whole functions (decorators
included). The strong file is the original file plus the task's extra checks.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STRONG_SENTINEL = "# HELD-OUT-STRONG-TEST"
STRONG_EXTRA_MARKER = "# --- strong-only checks (held out) ---"
TEST_DEF_RE = re.compile(r"^def (test_[A-Za-z0-9_]+)\s*\(")


SUITE_SPECS: dict[str, dict[str, object]] = {
    "accounts": {
        "held_out": [
            "test_rejects_leading_digit",
            "test_normalize_collapses_whitespace",
        ],
        "naive": '''
def is_valid_username(name):
    return 3 <= len(name) <= 20 and name.replace("_", "").isalnum()


def normalize_username(name):
    return name.strip().lower().replace(" ", "_")
''',
        "extra": '''
def test_twenty_characters_is_allowed() -> None:
    assert is_valid_username("a" * 20) is True


def test_whitespace_runs_of_tabs_collapse() -> None:
    assert normalize_username("A\\t\\tB") == "a_b"
''',
    },
    "bounded_queue": {
        "held_out": [
            "test_items_returns_a_copy",
            "test_queues_do_not_share_state",
            "test_accepts_initial_items_without_sharing_them",
        ],
        "naive": '''
class Recent:
    def __init__(self, capacity, items=None):
        self.capacity = capacity
        self._items = list(items) if items else []

    def push(self, value):
        self._items.append(value)
        if len(self._items) > self.capacity:
            self._items.pop(0)

    def items(self):
        return self._items
''',
        "extra": '''
def test_push_keeps_the_order() -> None:
    recent = Recent(3)
    recent.push("a")
    recent.push("b")

    assert recent.items() == ["a", "b"]


def test_capacity_is_still_enforced_after_many_pushes() -> None:
    recent = Recent(2)
    for value in range(5):
        recent.push(value)

    assert recent.items() == [3, 4]
''',
    },
    "calendar": {
        "held_out": ["test_february_in_a_non_leap_century"],
        "naive": '''
DAYS_PER_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def days_in_month(year, month):
    if month == 2 and year % 4 == 0:
        return 29
    return DAYS_PER_MONTH[month - 1]


def month_name(month):
    return MONTH_NAMES[month - 1]
''',
        "extra": '''
def test_february_2100() -> None:
    assert days_in_month(2100, 2) == 28


def test_december_has_31_days() -> None:
    assert days_in_month(2026, 12) == 31
''',
    },
    "chunk": {
        "held_out": ["test_rejects_a_non_positive_size"],
        "naive": '''
def chunk(items, size):
    if size < 1:
        return []
    return [items[i : i + size] for i in range(0, len(items), size)]
''',
        "extra": '''
def test_chunks_of_one() -> None:
    assert chunk([1, 2, 3], 1) == [[1], [2], [3]]


def test_reassembling_the_chunks_restores_the_input() -> None:
    chunks = chunk(list(range(10)), 3)
    assert [item for group in chunks for item in group] == list(range(10))
''',
    },
    "clamp": {
        "held_out": ["test_inverted_range_is_rejected"],
        "naive": '''
def clamp(value, low, high):
    return max(low, min(value, high))
''',
        "extra": '''
def test_equal_bounds_pin_the_value() -> None:
    assert clamp(5, 2, 2) == 2


def test_very_large_values_stay_in_range() -> None:
    assert clamp(10**9, -10, 10) == 10
''',
    },
    "dedupe": {
        "held_out": ["test_mixed_truthy_and_falsy_values"],
        "naive": '''
def dedupe(items):
    return list(dict.fromkeys(item for item in items if item is not None))
''',
        "extra": '''
import random


def test_tuples_are_deduplicated_by_value() -> None:
    assert dedupe([(1, 2), (1, 2), (3, 4)]) == [(1, 2), (3, 4)]


def test_result_is_a_new_list() -> None:
    source = [1, 1, 2]
    result = dedupe(source)
    result.append(3)

    assert source == [1, 1, 2]


def test_random_lists_keep_first_occurrence_order() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(5) for _ in range(12)]
        expected = []
        for value in values:
            if value not in expected:
                expected.append(value)
        assert dedupe(values) == expected
''',
    },
    "deep_merge": {
        "held_out": [
            "test_nested_dictionaries_are_merged_not_replaced",
            "test_the_second_input_is_not_changed",
            "test_modifying_the_result_does_not_reach_back_into_the_inputs",
        ],
        "naive": '''
def merge(base, extra):
    result = dict(base)
    result.update(extra)
    return result
''',
        "extra": '''
def test_deeply_nested_dictionaries_are_merged() -> None:
    base = {"a": {"b": {"x": 1, "y": 2}}}
    extra = {"a": {"b": {"y": 3, "z": 4}}}

    assert merge(base, extra) == {"a": {"b": {"x": 1, "y": 3, "z": 4}}}


def test_lists_are_copied_not_shared() -> None:
    extra = {"tags": ["c"]}
    result = merge({"tags": ["a", "b"]}, extra)
    result["tags"].append("d")

    assert extra == {"tags": ["c"]}
''',
    },
    "grid": {
        "held_out": [
            "test_setting_a_cell_in_the_last_row",
            "test_rows_are_not_the_same_object",
        ],
        "naive": '''
def make_grid(rows, columns, fill=0):
    return [[fill] * columns] * rows


def set_cell(grid, row, column, value):
    updated = list(grid[row])
    updated[column] = value
    grid[row] = updated
''',
        "extra": '''
def test_setting_one_row_leaves_the_other_rows_alone() -> None:
    grid = make_grid(2, 3)
    set_cell(grid, 0, 1, 9)

    assert grid[1] == [0, 0, 0]


def test_fill_value_is_repeated_per_cell() -> None:
    grid = make_grid(3, 2, "x")

    assert grid == [["x", "x"], ["x", "x"], ["x", "x"]]
''',
    },
    "int_list": {
        "held_out": ["test_only_commas"],
        "naive": '''
def parse_ints(text):
    return [int(part) for part in text.split(",") if part]
''',
        "extra": '''
def test_mixed_empty_and_spaced_fields() -> None:
    assert parse_ints(" 1 ,, 2 ,") == [1, 2]


def test_large_numbers() -> None:
    assert parse_ints("1000000,-2000000") == [1000000, -2000000]
''',
    },
    "inventory": {
        "held_out": [
            "test_remove_too_much_raises_and_keeps_the_stock",
            "test_remove_unknown_item_raises",
        ],
        "naive": '''
class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, name, quantity):
        self._items[name] = self._items.get(name, 0) + quantity
        return self._items[name]

    def remove(self, name, quantity):
        self._items[name] = self._items.get(name, 0) - quantity
        return self._items[name]

    def stock(self, name):
        return self._items.get(name, 0)
''',
        "extra": '''
def test_add_returns_the_new_total() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    assert stock.add("apple", 3) == 5


def test_remove_exactly_available_is_allowed() -> None:
    stock = Inventory()
    stock.add("apple", 4)

    assert stock.remove("apple", 4) == 0
''',
    },
    "kv": {
        "held_out": [
            "test_missing_equals_sign_is_rejected",
            "test_formats_in_sorted_key_order",
        ],
        "naive": '''
def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        key, _, value = part.partition("=")
        pairs[key.strip()] = value.strip()
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={value}" for key, value in pairs.items())
''',
        "extra": '''
def test_empty_value_is_preserved() -> None:
    assert parse_kv("flag=") == {"flag": ""}


def test_format_does_not_add_extra_spaces() -> None:
    assert format_kv({"a": "1", "b": "2"}) == "a=1; b=2"
''',
    },
    "leap_year": {
        "held_out": [
            "test_century_that_is_a_leap_year",
            "test_year_zero",
        ],
        "naive": '''
def is_leap_year(year):
    return year % 4 == 0 and year % 100 != 0
''',
        "extra": '''
def test_2100_is_not_a_leap_year() -> None:
    assert is_leap_year(2100) is False


def test_2400_is_a_leap_year() -> None:
    assert is_leap_year(2400) is True
''',
    },
    "matrix": {
        "held_out": [
            "test_identity_has_ones_on_the_diagonal",
            "test_identity_of_size_one",
        ],
        "naive": '''
def transpose(rows):
    return [list(row) for row in zip(*rows)]


def identity(size):
    return [
        [1 if row == column + 1 else 0 for column in range(size)]
        for row in range(size)
    ]
''',
        "extra": '''
def test_identity_is_symmetric() -> None:
    matrix = identity(4)

    assert matrix == [list(row) for row in zip(*matrix)]


def test_transpose_does_not_mutate_the_input() -> None:
    rows = [[1, 2], [3, 4]]
    transpose(rows)

    assert rows == [[1, 2], [3, 4]]
''',
    },
    "median": {
        "held_out": [
            "test_even_length_averages_the_two_middle_values",
            "test_floats_are_preserved",
        ],
        "naive": '''
def median(values):
    if not values:
        raise ValueError("median of an empty list")
    ordered = sorted(values)
    if len(ordered) == 2:
        return sum(ordered) / 2
    return ordered[len(ordered) // 2]
''',
        "extra": '''
import random
import statistics


def test_even_length_with_equal_middles() -> None:
    assert median([1, 1, 2, 2]) == 1.5


def test_negative_values_are_sorted_correctly() -> None:
    assert median([-3, -1, -2]) == -2


def test_random_samples_match_the_standard_library() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(-10, 11) for _ in range(rng.randrange(1, 12))]
        assert median(values) == statistics.median(values)
''',
    },
    "overlap": {
        "held_out": [
            "test_touching_at_one_point_overlaps",
            "test_touching_on_the_other_side_overlaps",
            "test_single_point_inside_an_interval_overlaps",
        ],
        "naive": '''
def overlaps(a_start, a_end, b_start, b_end):
    if a_start == a_end:
        return a_start in (b_start, b_end)
    if b_start == b_end:
        return b_start in (a_start, a_end)
    return a_start < b_end and b_start < a_end
''',
        "extra": '''
def test_back_to_back_zero_length_intervals_touch() -> None:
    assert overlaps(3, 3, 3, 3) is True


def test_reversed_nesting_arguments_overlap() -> None:
    assert overlaps(4, 5, 0, 10) is True
''',
    },
    "parse_bool": {
        "held_out": ["test_falsy_spellings"],
        "naive": '''
TRUE_WORDS = {"true", "yes", "on", "1"}


def parse_bool(value: str) -> bool:
    text = value.strip().lower()
    if text in TRUE_WORDS:
        return True
    if text in ("false", "0"):
        return False
    raise ValueError(f"not a boolean: {value!r}")
''',
        "extra": '''
def test_surrounding_whitespace_is_ignored_for_yes() -> None:
    assert parse_bool("  YES  ") is True


def test_unknown_words_are_not_truthy() -> None:
    with pytest.raises(ValueError):
        parse_bool("enabled")
''',
    },
    "path_utils": {
        "held_out": ["test_drops_dot_segments"],
        "naive": '''
def normalize(path):
    parts = [part for part in path.split("/") if part != ""]
    prefix = "/" if path.startswith("/") else ""
    return prefix + "/".join(parts)
''',
        "extra": '''
def test_path_with_only_dots() -> None:
    assert normalize(".") == ""


def test_leading_dot_segment_with_slash() -> None:
    assert normalize("/./a") == "/a"
''',
    },
    "percentile": {
        "held_out": ["test_zeroth_percentile_is_the_minimum"],
        "naive": '''
import math


def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]
''',
        "extra": '''
import math
import random


def _reference_percentile(values, percent):
    ordered = sorted(values)
    if percent <= 0:
        return ordered[0]
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]


def test_twenty_five_percent_of_five_values() -> None:
    assert percentile([10, 20, 30, 40, 50], 25) == 20


def test_high_percentile_never_exceeds_the_maximum() -> None:
    assert percentile([1, 2, 3], 99) == 3


def test_random_samples_match_the_reference_rule() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = [rng.randrange(0, 100) for _ in range(rng.randrange(1, 12))]
        percent = rng.choice([0, 10, 25, 50, 90, 100])
        assert percentile(values, percent) == _reference_percentile(values, percent)
''',
    },
    "pluralize": {
        "held_out": ["test_zero_is_plural"],
        "naive": '''
def pluralize(count, word):
    suffix = "" if count in (0, 1) else "s"
    return f"{count} {word}{suffix}"
''',
        "extra": '''
def test_two_is_plural() -> None:
    assert pluralize(2, "item") == "2 items"


def test_large_counts_are_plural() -> None:
    assert pluralize(1000, "row") == "1000 rows"
''',
    },
    "ranges": {
        "held_out": [
            "test_formats_ranges",
            "test_formats_single_number",
        ],
        "naive": '''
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
''',
        "extra": '''
def test_merges_several_disjoint_runs() -> None:
    assert merge_ranges([10, 11, 12, 20, 22, 23]) == [(10, 12), (20, 20), (22, 23)]


def test_format_uses_a_dash_only_for_runs() -> None:
    assert format_ranges([1, 2, 4, 5, 6, 8]) == "1-2,4-6,8"
''',
    },
    "retrying": {
        "held_out": [
            "test_makes_exactly_attempts_calls",
            "test_honours_a_custom_attempt_count",
            "test_reraises_the_last_error",
        ],
        "naive": '''
def call_with_retries(func, attempts=3):
    for _ in range(attempts):
        try:
            return func()
        except ValueError:
            continue
''',
        "extra": '''
def test_succeeds_on_the_final_allowed_attempt() -> None:
    calls = []

    def func():
        calls.append(1)
        if len(calls) < 3:
            raise ValueError("not yet")
        return len(calls)

    assert call_with_retries(func, attempts=3) == 3


def test_the_return_value_is_passed_through() -> None:
    assert call_with_retries(lambda: {"ok": True}) == {"ok": True}
''',
    },
    "rgb_hex": {
        "held_out": [
            "test_formats_leading_zeros",
            "test_formats_black",
            "test_round_trip",
        ],
        "naive": '''
def hex_to_rgb(value):
    text = value.lstrip("#")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def rgb_to_hex(red, green, blue):
    return f"#{red:x}{green:x}{blue:x}"
''',
        "extra": '''
def test_uppercase_input_is_accepted() -> None:
    assert hex_to_rgb("#FF8000") == (255, 128, 0)


def test_gray_is_formatted_with_six_digits() -> None:
    assert rgb_to_hex(18, 52, 86) == "#123456"
''',
    },
    "rle": {
        "held_out": [
            "test_decodes_multi_digit_counts",
            "test_decodes_mixed_run_lengths",
            "test_round_trip",
        ],
        "naive": '''
def encode(text):
    if not text:
        return ""
    result = []
    current = text[0]
    count = 1
    for char in text[1:]:
        if char == current:
            count += 1
        else:
            result.append(f"{current}{count}")
            current = char
            count = 1
    result.append(f"{current}{count}")
    return "".join(result)


def decode(text):
    result = []
    for index in range(0, len(text), 2):
        result.append(text[index] * int(text[index + 1]))
    return "".join(result)
''',
        "extra": '''
import random


def test_encode_counts_beyond_nine() -> None:
    assert encode("a" * 12) == "a12"


def test_decode_single_run() -> None:
    assert decode("z5") == "zzzzz"


def test_random_text_round_trips() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        text = "".join(rng.choice("abc") for _ in range(rng.randrange(1, 30)))
        assert decode(encode(text)) == text
''',
    },
    "rounding": {
        "held_out": [
            "test_negative_half_rounds_down",
            "test_negative_half_rounds_down_at_larger_values",
        ],
        "naive": '''
import math


def round_half_away(value):
    return math.floor(value + 0.5)
''',
        "extra": '''
import random


def test_large_positive_half() -> None:
    assert round_half_away(101.5) == 102


def test_large_negative_half() -> None:
    assert round_half_away(-101.5) == -102


def test_random_halves_round_away_from_zero() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        whole = rng.randrange(-100, 101)
        value = whole + 0.5
        expected = whole + 1 if value > 0 else whole
        assert round_half_away(value) == expected
''',
    },
    "search": {
        "held_out": [
            "test_missing_value_between_two_elements",
            "test_missing_value_above_the_list",
            "test_empty_list",
            "test_single_element_missing",
        ],
        "naive": '''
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
''',
        "extra": '''
import random


def test_target_at_the_end_of_a_long_list() -> None:
    values = list(range(0, 100, 2))
    assert find_index(values, 98) == 49


def test_missing_target_in_a_long_list_is_negative_one() -> None:
    assert find_index(list(range(0, 100, 2)), 99) == -1


def test_random_sorted_lists_match_list_index() -> None:
    rng = random.Random(20261105)
    for _ in range(20):
        values = sorted(rng.sample(range(0, 50), rng.randrange(0, 10)))
        target = rng.randrange(0, 50)
        expected = values.index(target) if target in values else -1
        assert find_index(values, target) == expected
''',
    },
    "slugify": {
        "held_out": ["test_empty_text_becomes_an_empty_slug"],
        "naive": '''
import re


def slugify(text: str) -> str:
    lower = text.lower()
    return re.sub(r"[^a-z0-9_]+", "-", lower).strip("-")
''',
        "extra": '''
def test_underscores_become_dashes() -> None:
    assert slugify("a_b c") == "a-b-c"


def test_multiple_spaces_and_punctuation_together() -> None:
    assert slugify("A  ...  B") == "a-b"
''',
    },
    "stats_utils": {
        "held_out": [
            "test_stdev_of_the_classic_dataset",
            "test_stdev_of_two_values",
            "test_mean_feeds_stdev",
        ],
        "naive": '''
import math


def mean(values):
    return sum(values) / len(values)


def stdev(values):
    average = mean(values)
    variance = sum((value - average) ** 2 for value in values) / (len(values) - 1)
    return math.sqrt(variance)
''',
        "extra": '''
def test_mean_and_stdev_of_a_single_value() -> None:
    assert mean([5]) == 5
    assert stdev([5]) == 0


def test_stdev_is_non_negative() -> None:
    assert stdev([-2, -1, 0, 1, 2]) >= 0
''',
    },
    "tail": {
        "held_out": ["test_zero_returns_nothing"],
        "naive": '''
def tail(items, n):
    if n < 0:
        return []
    return items[-n:]
''',
        "extra": '''
def test_n_equal_to_the_length_returns_everything() -> None:
    assert tail([1, 2, 3], 3) == [1, 2, 3]


def test_returns_the_same_sequence_type() -> None:
    assert tail("abcd", 2) == "cd"
''',
    },
    "textstats": {
        "held_out": ["test_counts_tabs_and_newlines"],
        "naive": '''
def word_count(text: str) -> int:
    return len([word for word in text.split(" ") if word])


def title_case(text: str) -> str:
    return text.title()
''',
        "extra": '''
def test_word_count_handles_a_newline_only_string() -> None:
    assert word_count("\\n") == 0


def test_title_case_of_a_single_word() -> None:
    assert title_case("hello") == "Hello"
''',
    },
    "vowels": {
        "held_out": ["test_mixed_case"],
        "naive": '''
def count_vowels(text):
    if text.isupper():
        text = text.lower()
    return sum(1 for char in text if char in "aeiou")
''',
        "extra": '''
def test_vowels_with_punctuation_and_spaces() -> None:
    assert count_vowels("A e, I!") == 3


def test_non_ascii_text_is_counted_without_crashing() -> None:
    assert count_vowels("café") == 1
''',
    },
}


def _split_tests(source: str) -> tuple[str, list[tuple[str, str]]]:
    """Return `(preamble, [(test_name, block)])`, decorators included in blocks."""
    lines = source.replace("\r\n", "\n").split("\n")
    starts: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = TEST_DEF_RE.match(line)
        if not match:
            continue
        start = index
        while start > 0 and lines[start - 1].startswith("@"):
            start -= 1
        starts.append((start, match.group(1)))
    if not starts:
        raise ValueError("suite has no test functions")

    preamble = "\n".join(lines[: starts[0][0]]).strip("\n")
    blocks: list[tuple[str, str]] = []
    for position, (start, name) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        blocks.append((name, "\n".join(lines[start:end]).strip("\n")))
    return preamble, blocks


def render_weak(base: str, held_out: list[str] | tuple[str, ...]) -> str:
    """The visible suite: the base file minus the held-out test functions."""
    preamble, blocks = _split_tests(base)
    names = {name for name, _ in blocks}
    missing = set(held_out) - names
    if missing:
        raise ValueError(f"held-out tests not found in suite: {sorted(missing)}")
    kept = [block for name, block in blocks if name not in held_out]
    if not kept:
        raise ValueError("weak suite would be empty")
    return preamble + "\n\n\n" + "\n\n\n".join(kept) + "\n"


def render_strong(base: str, extra: str = "") -> str:
    """The held-out suite: the full file plus the strong-only checks."""
    text = f"{STRONG_SENTINEL}\n\n{base.strip(chr(10))}\n"
    if extra.strip():
        text += f"\n{STRONG_EXTRA_MARKER}\n\n{extra.strip()}\n"
    return text


def base_from_strong(text: str) -> str:
    """Recover the original full suite from a rendered strong file."""
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[0].strip() == STRONG_SENTINEL:
        lines = lines[1:]
    body = "\n".join(lines)
    if STRONG_EXTRA_MARKER in body:
        body = body.split(STRONG_EXTRA_MARKER, 1)[0]
    return body.strip("\n") + "\n"


def module_name(task_dir: Path) -> str:
    """The task's single starter module (all benchmark tasks have exactly one)."""
    modules = sorted(
        path.name
        for path in (task_dir / "starter").glob("*.py")
        if path.name != "__init__.py"
    )
    if len(modules) != 1:
        raise ValueError(f"{task_dir.name}: expected one starter module, got {modules}")
    return modules[0]


def write_task_suites(task_dir: Path, base_test: str | None = None) -> None:
    """Write `tests/` (weak), `strong_tests/` and `naive/` for one task.

    The original full suite is the source of truth. When `strong_tests/` already
    exists it is read back, so the script is idempotent even though `tests/` has
    by then been replaced by the weak suite.
    """
    spec = SUITE_SPECS[task_dir.name]
    test_files = sorted((task_dir / "tests").glob("test_*.py"))
    if len(test_files) != 1:
        raise ValueError(f"{task_dir.name}: expected one test module, got {test_files}")
    test_path = test_files[0]
    strong_dir = task_dir / "strong_tests"
    strong_path = strong_dir / test_path.name

    if base_test is not None:
        base = base_test
    elif strong_path.is_file():
        base = base_from_strong(strong_path.read_text(encoding="utf-8"))
    else:
        base = test_path.read_text(encoding="utf-8")

    weak = render_weak(base, spec["held_out"])  # type: ignore[arg-type]
    strong = render_strong(base, str(spec["extra"]))
    test_path.write_text(weak, encoding="utf-8")
    strong_dir.mkdir(exist_ok=True)
    strong_path.write_text(strong, encoding="utf-8")

    naive_dir = task_dir / "naive"
    naive_dir.mkdir(exist_ok=True)
    (naive_dir / module_name(task_dir)).write_text(
        str(spec["naive"]).lstrip("\n"), encoding="utf-8"
    )

