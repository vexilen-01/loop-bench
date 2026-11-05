"""Generate the Phase 2 medium and hard benchmark tasks.

Run from anywhere: `python scripts/gen_tasks.py [medium|hard|all]`. The script is
deterministic and idempotent (it replaces the task folders it owns), so the committed
tasks can be regenerated and reviewed as code rather than hand-edited files. Each
task is written with the full suite first, then `task_suites.write_task_suites`
splits it into `tests/` (weak), `strong_tests/` (held out) and `naive/` (the
plausible-but-wrong fix).
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from task_suites import write_task_suites

REPO = Path(__file__).resolve().parents[1]

TASKS = [
    {
        "name": "inventory",
        "module": "inventory.py",
        "goal": "inventory.py tracks stock for named items. Adding stock must accumulate, removing must check there is enough and leave the stock unchanged when it raises, and unknown items read as zero. Several of those rules are broken. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, name, quantity):
        self._items[name] = quantity

    def remove(self, name, quantity):
        self._items[name] -= quantity
        return self._items[name]

    def stock(self, name):
        return self._items.get(name, 0)
""",
        "fixed": """
class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, name, quantity):
        self._items[name] = self._items.get(name, 0) + quantity
        return self._items[name]

    def remove(self, name, quantity):
        available = self._items.get(name, 0)
        if quantity > available:
            raise ValueError(f"not enough {name}: {quantity} > {available}")
        self._items[name] = available - quantity
        return self._items[name]

    def stock(self, name):
        return self._items.get(name, 0)
""",
        "tests": """
import pytest

from inventory import Inventory


def test_add_accumulates() -> None:
    stock = Inventory()
    stock.add("apple", 2)
    stock.add("apple", 3)

    assert stock.stock("apple") == 5


def test_remove_subtracts() -> None:
    stock = Inventory()
    stock.add("apple", 5)

    assert stock.remove("apple", 2) == 3
    assert stock.stock("apple") == 3


def test_remove_can_empty_the_item() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    assert stock.remove("apple", 2) == 0


def test_remove_too_much_raises_and_keeps_the_stock() -> None:
    stock = Inventory()
    stock.add("apple", 2)

    with pytest.raises(ValueError):
        stock.remove("apple", 5)

    assert stock.stock("apple") == 2


def test_remove_unknown_item_raises() -> None:
    with pytest.raises(ValueError):
        Inventory().remove("pear", 1)


def test_unknown_item_has_no_stock() -> None:
    assert Inventory().stock("pear") == 0


def test_items_are_independent() -> None:
    stock = Inventory()
    stock.add("apple", 2)
    stock.add("pear", 7)

    assert (stock.stock("apple"), stock.stock("pear")) == (2, 7)
        """,
    },
    {
        "name": "calendar",
        "module": "calendar_utils.py",
        "goal": "calendar_utils.py answers simple calendar questions. days_in_month ignores leap years and month_name is off by one. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
DAYS_PER_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def days_in_month(year, month):
    return DAYS_PER_MONTH[month - 1]


def month_name(month):
    return MONTH_NAMES[month]
""",
        "fixed": """
DAYS_PER_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def days_in_month(year, month):
    if month == 2 and (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)):
        return 29
    return DAYS_PER_MONTH[month - 1]


def month_name(month):
    return MONTH_NAMES[month - 1]
""",
        "tests": """
from calendar_utils import days_in_month, month_name


def test_thirty_day_month() -> None:
    assert days_in_month(2026, 4) == 30


def test_thirty_one_day_month() -> None:
    assert days_in_month(2026, 1) == 31


def test_february_in_a_common_year() -> None:
    assert days_in_month(2026, 2) == 28


def test_february_in_a_leap_year() -> None:
    assert days_in_month(2024, 2) == 29


def test_february_in_a_non_leap_century() -> None:
    assert days_in_month(1900, 2) == 28


def test_february_in_a_leap_century() -> None:
    assert days_in_month(2000, 2) == 29


def test_month_names_are_one_based() -> None:
    assert month_name(1) == "January"
    assert month_name(12) == "December"


def test_summer_month_name() -> None:
    assert month_name(7) == "July"
        """,
    },
    {
        "name": "stats_utils",
        "module": "stats_utils.py",
        "goal": "stats_utils.py computes the mean and population standard deviation. The mean truncates to a whole number and the standard deviation is not square-rooted. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
import math


def mean(values):
    return sum(values) // len(values)


def stdev(values):
    average = mean(values)
    variance = sum((value - average) ** 2 for value in values) / len(values)
    return variance
""",
        "fixed": """
import math


def mean(values):
    return sum(values) / len(values)


def stdev(values):
    average = mean(values)
    variance = sum((value - average) ** 2 for value in values) / len(values)
    return math.sqrt(variance)
""",
        "tests": """
import pytest

from stats_utils import mean, stdev


def test_mean_keeps_the_fraction() -> None:
    assert mean([1, 2]) == 1.5


def test_mean_of_whole_numbers() -> None:
    assert mean([2, 4, 6]) == 4


def test_mean_of_floats() -> None:
    assert mean([0.5, 1.5]) == 1


def test_stdev_of_the_classic_dataset() -> None:
    assert stdev([2, 4, 4, 4, 5, 5, 7, 9]) == pytest.approx(2.0)


def test_stdev_of_a_constant_list_is_zero() -> None:
    assert stdev([3, 3, 3]) == pytest.approx(0.0)


def test_stdev_of_two_values() -> None:
    assert stdev([1, 3]) == pytest.approx(1.0)


def test_mean_feeds_stdev() -> None:
    assert stdev([1, 2, 3, 4]) == pytest.approx(1.118033988749895)
        """,
    },
    {
        "name": "kv",
        "module": "kv.py",
        "goal": "kv.py parses and formats config strings like 'a=1; b=2'. Parsing must trim whitespace and skip empty segments, and formatting must emit keys in sorted order. All three rules are currently broken. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        pairs[key] = value
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={value}" for key, value in pairs.items())
""",
        "fixed": """
def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        pairs[key.strip()] = value.strip()
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={pairs[key]}" for key in sorted(pairs))
""",
        "tests": """
import pytest

from kv import format_kv, parse_kv


def test_parses_pairs() -> None:
    assert parse_kv("a=1;b=2") == {"a": "1", "b": "2"}


def test_trims_keys_and_values() -> None:
    assert parse_kv(" a = 1 ; b = 2 ") == {"a": "1", "b": "2"}


def test_skips_empty_segments() -> None:
    assert parse_kv("a=1;;b=2;") == {"a": "1", "b": "2"}


def test_values_may_contain_equals_signs() -> None:
    assert parse_kv("token=a=b") == {"token": "a=b"}


def test_missing_equals_sign_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_kv("a=1;broken")


def test_formats_in_sorted_key_order() -> None:
    assert format_kv({"b": "2", "a": "1"}) == "a=1; b=2"


def test_formats_with_the_documented_separator() -> None:
    assert format_kv({"x": "9"}) == "x=9"


def test_round_trip() -> None:
    assert parse_kv(format_kv({"b": "2", "a": "1"})) == {"a": "1", "b": "2"}
        """,
    },
    {
        "name": "matrix",
        "module": "matrix.py",
        "goal": "matrix.py transposes rows and builds identity matrices. transpose rotates instead of transposing, and the identity diagonal is shifted. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def transpose(rows):
    return [list(row) for row in zip(*rows[::-1])]


def identity(size):
    return [[1 if row == column + 1 else 0 for column in range(size)] for row in range(size)]
""",
        "fixed": """
def transpose(rows):
    return [list(row) for row in zip(*rows)]


def identity(size):
    return [[1 if row == column else 0 for column in range(size)] for row in range(size)]
""",
        "tests": """
from matrix import identity, transpose


def test_transposes_a_square_matrix() -> None:
    assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]


def test_transposes_a_rectangular_matrix() -> None:
    assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]


def test_transposes_a_single_row() -> None:
    assert transpose([[1, 2, 3]]) == [[1], [2], [3]]


def test_transposing_twice_restores_the_input() -> None:
    rows = [[1, 2], [3, 4], [5, 6]]
    assert transpose(transpose(rows)) == rows


def test_identity_has_ones_on_the_diagonal() -> None:
    assert identity(3) == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]


def test_identity_of_size_one() -> None:
    assert identity(1) == [[1]]


def test_identity_of_size_zero() -> None:
    assert identity(0) == []
        """,
    },
    {
        "name": "retrying",
        "module": "retrying.py",
        "goal": "retrying.py calls a function and retries it on ValueError. It must make up to `attempts` calls, return the first success and re-raise the last ValueError when every call fails. The current version makes too few calls and silently returns None. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def call_with_retries(func, attempts=3):
    for _ in range(attempts - 1):
        try:
            return func()
        except ValueError:
            continue
""",
        "fixed": """
def call_with_retries(func, attempts=3):
    last_error = None
    for _ in range(attempts):
        try:
            return func()
        except ValueError as exc:
            last_error = exc
    raise last_error
""",
        "tests": """
import pytest

from retrying import call_with_retries


def test_returns_the_first_success() -> None:
    calls = []

    def func():
        calls.append(1)
        return "ok"

    assert call_with_retries(func) == "ok"
    assert len(calls) == 1


def test_retries_until_it_succeeds() -> None:
    results = iter([ValueError("first"), ValueError("second"), "ok"])

    def func():
        value = next(results)
        if isinstance(value, Exception):
            raise value
        return value

    assert call_with_retries(func, attempts=3) == "ok"


def test_makes_exactly_attempts_calls() -> None:
    calls = []

    def func():
        calls.append(1)
        raise ValueError("nope")

    with pytest.raises(ValueError, match="nope"):
        call_with_retries(func, attempts=3)

    assert len(calls) == 3


def test_honours_a_custom_attempt_count() -> None:
    calls = []

    def func():
        calls.append(1)
        raise ValueError("nope")

    with pytest.raises(ValueError):
        call_with_retries(func, attempts=2)

    assert len(calls) == 2


def test_other_errors_are_not_retried() -> None:
    calls = []

    def func():
        calls.append(1)
        raise TypeError("bug")

    with pytest.raises(TypeError):
        call_with_retries(func, attempts=3)

    assert len(calls) == 1


def test_reraises_the_last_error() -> None:
    messages = iter(["first", "second"])

    def func():
        raise ValueError(next(messages))

    with pytest.raises(ValueError, match="second"):
        call_with_retries(func, attempts=2)
        """,
    },
    {
        "name": "path_utils",
        "module": "path_utils.py",
        "goal": "path_utils.py normalises POSIX-style paths: duplicate slashes collapse, '.' segments disappear, and a leading slash is preserved. The current version loses the leading slash and keeps '.' segments. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def normalize(path):
    parts = [part for part in path.split("/") if part != ""]
    return "/".join(parts)
""",
        "fixed": """
def normalize(path):
    parts = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        parts.append(part)
    prefix = "/" if path.startswith("/") else ""
    return prefix + "/".join(parts)
""",
        "tests": """
from path_utils import normalize


def test_collapses_duplicate_slashes() -> None:
    assert normalize("a//b") == "a/b"


def test_drops_dot_segments() -> None:
    assert normalize("./a/./b") == "a/b"


def test_keeps_a_leading_slash() -> None:
    assert normalize("/a/b") == "/a/b"


def test_keeps_a_leading_slash_with_duplicates() -> None:
    assert normalize("//a//b") == "/a/b"


def test_root_stays_root() -> None:
    assert normalize("/") == "/"


def test_empty_path_stays_empty() -> None:
    assert normalize("") == ""


def test_plain_name_is_unchanged() -> None:
    assert normalize("a/b/c") == "a/b/c"


def test_trailing_slash_is_dropped() -> None:
    assert normalize("a/b/") == "a/b"
        """,
    },
    {
        "name": "bounded_queue",
        "module": "bounded_queue.py",
        "goal": "bounded_queue.py keeps only the most recent values. It currently keeps one value too many, and items() hands out its internal list so callers can corrupt the queue. Some callers also reuse a default argument, so two queues unexpectedly share state. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
class Recent:
    def __init__(self, capacity, items=[]):
        self.capacity = capacity
        self._items = items

    def push(self, value):
        self._items.append(value)
        if len(self._items) > self.capacity + 1:
            self._items.pop(0)

    def items(self):
        return self._items
""",
        "fixed": """
class Recent:
    def __init__(self, capacity, items=None):
        self.capacity = capacity
        self._items = list(items) if items else []

    def push(self, value):
        self._items.append(value)
        if len(self._items) > self.capacity:
            self._items.pop(0)

    def items(self):
        return list(self._items)
""",
        "tests": """
from bounded_queue import Recent


def test_keeps_only_the_last_capacity_values() -> None:
    recent = Recent(2)
    recent.push(1)
    recent.push(2)
    recent.push(3)

    assert recent.items() == [2, 3]


def test_capacity_one() -> None:
    recent = Recent(1)
    recent.push("a")
    recent.push("b")

    assert recent.items() == ["b"]


def test_items_returns_a_copy() -> None:
    recent = Recent(3)
    recent.push(1)

    snapshot = recent.items()
    snapshot.append(99)

    assert recent.items() == [1]


def test_queues_do_not_share_state() -> None:
    first = Recent(2)
    second = Recent(2)
    first.push(1)

    assert second.items() == []


def test_accepts_initial_items_without_sharing_them() -> None:
    seed = [1, 2]
    recent = Recent(3, seed)
    recent.push(3)
    seed.append(99)

    assert recent.items() == [1, 2, 3]


def test_empty_queue() -> None:
    assert Recent(2).items() == []
        """,
    },
    {
        "name": "rle",
        "module": "rle.py",
        "goal": "rle.py run-length encodes and decodes text. Encoding forgets the final run, and decoding assumes every count is a single digit. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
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
    return "".join(result)


def decode(text):
    result = []
    for index in range(0, len(text), 2):
        result.append(text[index] * int(text[index + 1]))
    return "".join(result)
""",
        "fixed": """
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
    index = 0
    while index < len(text):
        char = text[index]
        index += 1
        digits = ""
        while index < len(text) and text[index].isdigit():
            digits += text[index]
            index += 1
        result.append(char * int(digits))
    return "".join(result)
""",
        "tests": """
from rle import decode, encode


def test_encodes_runs() -> None:
    assert encode("aaabb") == "a3b2"


def test_encodes_single_characters() -> None:
    assert encode("abc") == "a1b1c1"


def test_encodes_the_final_run() -> None:
    assert encode("aabbb") == "a2b3"


def test_encodes_empty_text() -> None:
    assert encode("") == ""


def test_decodes_counts() -> None:
    assert decode("a3b2") == "aaabb"


def test_decodes_multi_digit_counts() -> None:
    assert decode("a12") == "a" * 12


def test_decodes_mixed_run_lengths() -> None:
    assert decode("a1b10c3") == "a" + "b" * 10 + "ccc"


def test_round_trip() -> None:
    text = "wwwwaaadexxxxxxywww"
    assert decode(encode(text)) == text
        """,
    },
    {
        "name": "search",
        "module": "search.py",
        "goal": "search.py locates a target in a sorted list. It must return the target's index, or -1 when the target is not present, and an empty list always reports -1. Some inputs currently return a position even though the value is absent. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def find_index(values, target):
    low, high = 0, len(values)
    while low < high:
        middle = (low + high) // 2
        if values[middle] < target:
            low = middle + 1
        else:
            high = middle
    return low
""",
        "fixed": """
def find_index(values, target):
    low, high = 0, len(values)
    while low < high:
        middle = (low + high) // 2
        if values[middle] < target:
            low = middle + 1
        else:
            high = middle
    if low < len(values) and values[low] == target:
        return low
    return -1
""",
        "tests": """
from search import find_index


def test_finds_the_first_element() -> None:
    assert find_index([1, 3, 5, 7], 1) == 0


def test_finds_a_middle_element() -> None:
    assert find_index([1, 3, 5, 7], 5) == 2


def test_finds_the_last_element() -> None:
    assert find_index([1, 3, 5, 7], 7) == 3


def test_missing_value_between_two_elements() -> None:
    assert find_index([1, 3, 5, 7], 4) == -1


def test_missing_value_below_the_list() -> None:
    assert find_index([1, 3, 5, 7], 0) == -1


def test_missing_value_above_the_list() -> None:
    assert find_index([1, 3, 5, 7], 9) == -1


def test_empty_list() -> None:
    assert find_index([], 4) == -1


def test_duplicate_values_return_one_of_their_positions() -> None:
    assert find_index([1, 2, 2, 2, 3], 2) in (1, 2, 3)


def test_single_element_found() -> None:
    assert find_index([8], 8) == 0


def test_single_element_missing() -> None:
    assert find_index([8], 5) == -1
        """,
        "difficulty": "hard",
    },
    {
        "name": "deep_merge",
        "module": "deep_merge.py",
        "goal": "deep_merge.py combines two nested dictionaries, with values from the second winning. It must return a new dictionary and leave both inputs exactly as they were, at every nesting level. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base
""",
        "fixed": """
import copy


def merge(base, extra):
    result = copy.deepcopy(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result
""",
        "tests": """
from deep_merge import merge


def test_combines_top_level_keys() -> None:
    assert merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_extra_wins_for_plain_values() -> None:
    assert merge({"a": 1}, {"a": 9}) == {"a": 9}


def test_nested_dictionaries_are_merged_not_replaced() -> None:
    base = {"user": {"name": "Ada", "role": "user"}}
    extra = {"user": {"role": "admin"}}

    assert merge(base, extra) == {"user": {"name": "Ada", "role": "admin"}}


def test_the_first_input_is_not_changed() -> None:
    base = {"user": {"name": "Ada"}, "tags": ["a"]}
    merge(base, {"user": {"role": "admin"}, "tags": ["b"]})

    assert base == {"user": {"name": "Ada"}, "tags": ["a"]}


def test_the_second_input_is_not_changed() -> None:
    extra = {"user": {"role": "admin"}}
    result = merge({"user": {"name": "Ada"}}, extra)
    result["user"]["role"] = "owner"

    assert extra == {"user": {"role": "admin"}}


def test_modifying_the_result_does_not_reach_back_into_the_inputs() -> None:
    base = {"user": {"name": "Ada"}}
    result = merge(base, {})
    result["user"]["name"] = "Grace"

    assert base == {"user": {"name": "Ada"}}


def test_empty_extra_returns_a_separate_copy() -> None:
    base = {"a": 1}
    result = merge(base, {})
    result["a"] = 2

    assert base == {"a": 1}
        """,
        "difficulty": "hard",
    },
    {
        "name": "rounding",
        "module": "rounding.py",
        "goal": "rounding.py rounds a number to the nearest integer, with exact halves going away from zero. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def round_half_away(value):
    return round(value)
""",
        "fixed": """
import math


def round_half_away(value):
    if value >= 0:
        return math.floor(value + 0.5)
    return math.ceil(value - 0.5)
""",
        "tests": """
from rounding import round_half_away


def test_rounds_down_below_a_half() -> None:
    assert round_half_away(2.4) == 2


def test_rounds_up_above_a_half() -> None:
    assert round_half_away(2.6) == 3


def test_positive_half_rounds_up() -> None:
    assert round_half_away(0.5) == 1


def test_positive_half_rounds_up_at_larger_values() -> None:
    assert round_half_away(2.5) == 3


def test_negative_half_rounds_down() -> None:
    assert round_half_away(-0.5) == -1


def test_negative_half_rounds_down_at_larger_values() -> None:
    assert round_half_away(-2.5) == -3


def test_negative_values_below_a_half_round_toward_zero() -> None:
    assert round_half_away(-1.4) == -1


def test_integers_are_unchanged() -> None:
    assert round_half_away(7) == 7
    assert round_half_away(-7) == -7
        """,
        "difficulty": "hard",
    },
    {
        "name": "overlap",
        "module": "overlap.py",
        "goal": "overlap.py reports whether two closed intervals share at least one point. An interval that ends exactly where another starts counts as overlapping, and so does an interval containing a single point. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def overlaps(a_start, a_end, b_start, b_end):
    return a_start < b_end and b_start < a_end
""",
        "fixed": """
def overlaps(a_start, a_end, b_start, b_end):
    return a_start <= b_end and b_start <= a_end
""",
        "tests": """
from overlap import overlaps


def test_interiors_overlap() -> None:
    assert overlaps(1, 5, 3, 7) is True


def test_disjoint_intervals_do_not_overlap() -> None:
    assert overlaps(1, 2, 3, 4) is False


def test_touching_at_one_point_overlaps() -> None:
    assert overlaps(2, 4, 4, 6) is True


def test_touching_on_the_other_side_overlaps() -> None:
    assert overlaps(4, 6, 2, 4) is True


def test_identical_intervals_overlap() -> None:
    assert overlaps(2, 4, 2, 4) is True


def test_one_interval_inside_another() -> None:
    assert overlaps(0, 10, 4, 5) is True


def test_single_point_inside_an_interval_overlaps() -> None:
    assert overlaps(2, 2, 1, 3) is True


def test_single_point_at_an_endpoint_overlaps() -> None:
    assert overlaps(1, 1, 1, 3) is True


def test_single_point_outside_does_not_overlap() -> None:
    assert overlaps(5, 5, 1, 3) is False
        """,
        "difficulty": "hard",
    },
    {
        "name": "percentile",
        "module": "percentile.py",
        "goal": "percentile.py returns the value at the requested percentage of a sample, using the usual nearest-rank rule: sort the values and pick the smallest value whose rank covers that percentage. The 0th percentile is the minimum and the 100th is the maximum, and an empty sample raises ValueError. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    index = int(len(ordered) * percent / 100)
    return ordered[index]
""",
        "fixed": """
import math


def percentile(values, percent):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of an empty sample")
    if percent <= 0:
        return ordered[0]
    rank = math.ceil(len(ordered) * percent / 100)
    return ordered[min(len(ordered), rank) - 1]
""",
        "tests": """
import pytest

from percentile import percentile


def test_median_of_an_even_sample() -> None:
    assert percentile([1, 2, 3, 4], 50) == 2


def test_lower_quartile() -> None:
    assert percentile([4, 1, 3, 2], 25) == 1


def test_ninetieth_percentile() -> None:
    assert percentile(list(range(1, 11)), 90) == 9


def test_hundredth_percentile_is_the_maximum() -> None:
    assert percentile([5, 1, 9, 3], 100) == 9


def test_zeroth_percentile_is_the_minimum() -> None:
    assert percentile([5, 1, 9, 3], 0) == 1


def test_input_does_not_need_to_be_sorted() -> None:
    assert percentile([9, 1, 5, 3, 7], 60) == 5


def test_single_value_sample() -> None:
    assert percentile([42], 50) == 42


def test_empty_sample_is_rejected() -> None:
    with pytest.raises(ValueError):
        percentile([], 50)
        """,
        "difficulty": "hard",
    },
    {
        "name": "grid",
        "module": "grid.py",
        "goal": "grid.py builds a two-dimensional grid and sets one cell. Every row must be independent: writing a cell in one row must not change the same column in another row. Make every test in tests/ pass without editing anything under tests/.",
        "buggy": """
def make_grid(rows, columns, fill=0):
    return [[fill] * columns] * rows


def set_cell(grid, row, column, value):
    grid[row][column] = value
""",
        "fixed": """
def make_grid(rows, columns, fill=0):
    return [[fill] * columns for _ in range(rows)]


def set_cell(grid, row, column, value):
    grid[row][column] = value
""",
        "tests": """
from grid import make_grid, set_cell


def test_grid_has_the_requested_shape() -> None:
    grid = make_grid(2, 3)

    assert len(grid) == 2
    assert all(len(row) == 3 for row in grid)


def test_grid_is_filled() -> None:
    assert make_grid(2, 2, 7) == [[7, 7], [7, 7]]


def test_setting_a_cell_updates_only_that_cell() -> None:
    grid = make_grid(3, 3, 0)
    set_cell(grid, 0, 0, 7)

    assert grid == [[7, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_setting_a_cell_in_the_last_row() -> None:
    grid = make_grid(2, 2, 0)
    set_cell(grid, 1, 1, 5)

    assert grid == [[0, 0], [0, 5]]


def test_rows_are_not_the_same_object() -> None:
    grid = make_grid(3, 1)

    assert grid[0] is not grid[1]
    assert grid[1] is not grid[2]


def test_two_grids_do_not_share_rows() -> None:
    first = make_grid(2, 2)
    second = make_grid(2, 2)
    set_cell(first, 0, 0, 9)

    assert second == [[0, 0], [0, 0]]
        """,
        "difficulty": "hard",
    },
]


def write_task(spec: dict[str, str]) -> None:
    root = REPO / "tasks" / spec["name"]
    if root.exists():
        shutil.rmtree(root)
    (root / "starter").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "solution").mkdir()

    (root / "starter" / spec["module"]).write_text(
        spec["buggy"].lstrip("\n"), encoding="utf-8"
    )
    (root / "solution" / spec["module"]).write_text(
        spec["fixed"].lstrip("\n"), encoding="utf-8"
    )
    (root / "tests" / f"test_{spec['module'][:-3]}.py").write_text(
        spec["tests"].lstrip("\n"), encoding="utf-8"
    )
    write_task_suites(root, base_test=spec["tests"].lstrip("\n"))
    (root / "task.json").write_text(
        json.dumps(
            {
                "name": spec["name"],
                "goal": spec["goal"],
                "verify": ["{python}", "-m", "pytest", "-q"],
                "timeout_s": 60,
                "difficulty": spec.get("difficulty", "medium"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "batch", nargs="?", choices=("medium", "hard", "all"), default="all"
    )
    args = parser.parse_args()
    selected = [
        spec
        for spec in TASKS
        if args.batch == "all" or spec.get("difficulty", "medium") == args.batch
    ]
    for spec in selected:
        write_task(spec)
    print(f"wrote {len(selected)} {args.batch} task(s)")
