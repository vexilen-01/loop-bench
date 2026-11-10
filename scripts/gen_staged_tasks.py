"""Generate the eleven staged benchmark tasks.

Staged tasks are the Phase 3 pilot set. They are ordinary benchmark tasks with
the same `starter/`, `tests/` (weak), `strong_tests/` (held out), `naive/` and
`solution/` layout as the core set, tagged `"suite": "staged"` in `task.json`.

Each task is written from this table, so the weak/strong split and the naive
variant are reviewable as code. Run from anywhere:

    python scripts/gen_staged_tasks.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from task_suites import render_strong, render_weak  # noqa: E402

REPO = Path(__file__).resolve().parents[1]

STAGED_SPECS: dict[str, dict[str, object]] = {
    "roman": {
        "module": "roman.py",
        "difficulty": "medium",
        "goal": (
            "roman.py converts integers to Roman numerals. It must use subtractive "
            "notation for every place (IV, IX, XL, XC, CD, CM) and reject numbers "
            "outside 1-3999. Make every test in tests/ pass without editing anything "
            "under tests/."
        ),
        "starter": '''
VALUES = [
    (1000, "M"),
    (500, "D"),
    (100, "C"),
    (50, "L"),
    (10, "X"),
    (5, "V"),
    (1, "I"),
]


def to_roman(number):
    if not 1 <= number <= 3999:
        raise ValueError("number must be between 1 and 3999")
    result = ""
    for value, symbol in VALUES:
        while number >= value:
            result += symbol
            number -= value
    return result
''',
        "solution": '''
VALUES = [
    (1000, "M"),
    (900, "CM"),
    (500, "D"),
    (400, "CD"),
    (100, "C"),
    (90, "XC"),
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
]


def to_roman(number):
    if not 1 <= number <= 3999:
        raise ValueError("number must be between 1 and 3999")
    result = ""
    for value, symbol in VALUES:
        while number >= value:
            result += symbol
            number -= value
    return result
''',
        "naive": '''
VALUES = [
    (1000, "M"),
    (500, "D"),
    (100, "C"),
    (50, "L"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
]


def to_roman(number):
    if not 1 <= number <= 3999:
        raise ValueError("number must be between 1 and 3999")
    result = ""
    for value, symbol in VALUES:
        while number >= value:
            result += symbol
            number -= value
    return result
''',
        "tests": '''
import pytest

from roman import to_roman


def test_one() -> None:
    assert to_roman(1) == "I"


def test_five() -> None:
    assert to_roman(5) == "V"


def test_ten() -> None:
    assert to_roman(10) == "X"


def test_four_uses_subtraction() -> None:
    assert to_roman(4) == "IV"


def test_nine_uses_subtraction() -> None:
    assert to_roman(9) == "IX"


def test_two_thousand_twenty_four() -> None:
    assert to_roman(2024) == "MMXXIV"


def test_forty() -> None:
    assert to_roman(40) == "XL"


def test_ninety() -> None:
    assert to_roman(90) == "XC"


def test_four_hundred() -> None:
    assert to_roman(400) == "CD"


def test_nine_hundred() -> None:
    assert to_roman(900) == "CM"


def test_largest_supported_number() -> None:
    assert to_roman(3999) == "MMMCMXCIX"
''',
        "held_out": [
            "test_forty",
            "test_ninety",
            "test_four_hundred",
            "test_nine_hundred",
            "test_largest_supported_number",
        ],
        "extra": '''
def test_one_thousand_nine_hundred_ninety_four() -> None:
    assert to_roman(1994) == "MCMXCIV"


def test_out_of_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_roman(0)
    with pytest.raises(ValueError):
        to_roman(4000)
''',
    },
    "duration": {
        "module": "duration.py",
        "difficulty": "medium",
        "goal": (
            "duration.py formats a number of seconds as a compact duration such as "
            "'1h 2m 3s'. Zero components are omitted, zero seconds is '0s', and a "
            "negative duration must raise ValueError. The current version emits every "
            "component and mishandles the minute rollover. Make every test in tests/ "
            "pass without editing anything under tests/."
        ),
        "starter": '''
def format_duration(seconds):
    hours = seconds // 3600
    minutes = seconds // 60
    remainder = seconds % 60
    return f"{hours}h {minutes}m {remainder}s"
''',
        "solution": '''
def format_duration(seconds):
    if seconds < 0:
        raise ValueError("duration must not be negative")
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)
''',
        "naive": '''
def format_duration(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts)
''',
        "tests": '''
import pytest

from duration import format_duration


def test_zero_is_zero_seconds() -> None:
    assert format_duration(0) == "0s"


def test_seconds_only() -> None:
    assert format_duration(5) == "5s"


def test_fifty_nine_seconds() -> None:
    assert format_duration(59) == "59s"


def test_minutes_and_seconds() -> None:
    assert format_duration(65) == "1m 5s"


def test_hours_minutes_and_seconds() -> None:
    assert format_duration(3661) == "1h 1m 1s"


def test_negative_is_rejected() -> None:
    with pytest.raises(ValueError):
        format_duration(-1)


def test_exact_hour() -> None:
    assert format_duration(3600) == "1h"


def test_two_hours_two_minutes_two_seconds() -> None:
    assert format_duration(7322) == "2h 2m 2s"
''',
        "held_out": [
            "test_negative_is_rejected",
            "test_exact_hour",
            "test_two_hours_two_minutes_two_seconds",
        ],
        "extra": '''
def test_exact_minute() -> None:
    assert format_duration(60) == "1m"


def test_negative_one_hundred_is_rejected() -> None:
    with pytest.raises(ValueError):
        format_duration(-100)
''',
    },
    "initials": {
        "module": "initials.py",
        "difficulty": "easy",
        "goal": (
            "initials.py returns the uppercase initials of a name, splitting on "
            "whitespace and hyphens and ignoring extra separators. An empty name "
            "returns an empty string. The current version "
            "splits only on single spaces, keeps the original case and crashes on "
            "repeated spaces. Make every test in tests/ pass without editing anything "
            "under tests/."
        ),
        "starter": '''
def initials(name):
    return "".join(part[0] for part in name.split(" "))
''',
        "solution": '''
import re


def initials(name):
    parts = [part for part in re.split(r"[\\s-]+", name.strip()) if part]
    return "".join(part[0] for part in parts).upper()
''',
        "naive": '''
import re


def initials(name):
    parts = [part for part in re.split(r"\\s+", name.strip()) if part]
    return "".join(part[0] for part in parts).upper()
''',
        "tests": '''
from initials import initials


def test_lowercase_name_is_uppercased() -> None:
    assert initials("ada lovelace") == "AL"


def test_extra_whitespace_is_ignored() -> None:
    assert initials("  Ada   Lovelace  ") == "AL"


def test_two_words() -> None:
    assert initials("grace hopper") == "GH"


def test_hyphenated_name_has_three_initials() -> None:
    assert initials("Jean-Luc Picard") == "JLP"


def test_empty_name() -> None:
    assert initials("") == ""
''',
        "held_out": ["test_hyphenated_name_has_three_initials", "test_empty_name"],
        "extra": '''
def test_single_name() -> None:
    assert initials("Ada") == "A"


def test_mixed_whitespace_and_hyphen() -> None:
    assert initials("  mary-jane   watson ") == "MJW"
''',
    },
    "isbn10": {
        "module": "isbn10.py",
        "difficulty": "hard",
        "goal": (
            "isbn10.py validates ISBN-10 strings. Spaces and hyphens are ignored, the "
            "length must be ten, the first nine characters must be digits, and the last "
            "character may be an uppercase 'X' (worth 10) or a digit. An uppercase 'X' is "
            "the only letter allowed: a lowercase 'x' is invalid. The weighted checksum "
            "must be divisible by 11. The current version only checks the raw length. Make "
            "every test in tests/ pass without editing anything under tests/."
        ),
        "starter": '''
def is_valid_isbn10(value):
    return len(value) == 10
''',
        "solution": '''
import re

CLEAN_RE = re.compile(r"[\\s-]")


def is_valid_isbn10(value):
    cleaned = CLEAN_RE.sub("", value)
    if len(cleaned) != 10:
        return False
    if not cleaned[:9].isdigit():
        return False
    if cleaned[-1] not in "0123456789X":
        return False
    digits = [int(char) for char in cleaned[:9]]
    digits.append(10 if cleaned[-1] == "X" else int(cleaned[-1]))
    total = sum((10 - index) * digit for index, digit in enumerate(digits))
    return total % 11 == 0
''',
        "naive": '''
def is_valid_isbn10(value):
    cleaned = value.replace("-", "").replace(" ", "")
    if len(cleaned) != 10:
        return False
    total = 0
    for index, char in enumerate(cleaned):
        total += (10 - index) * int(char)
    return total % 11 == 0
''',
        "tests": '''
from isbn10 import is_valid_isbn10


def test_valid_isbn() -> None:
    assert is_valid_isbn10("0306406152") is True


def test_wrong_check_digit_is_invalid() -> None:
    assert is_valid_isbn10("0306406153") is False


def test_hyphens_are_ignored() -> None:
    assert is_valid_isbn10("0-306-40615-2") is True


def test_spaces_are_ignored() -> None:
    assert is_valid_isbn10("0 306 40615 2") is True


def test_too_short_is_invalid() -> None:
    assert is_valid_isbn10("123") is False


def test_all_zeros_is_valid() -> None:
    assert is_valid_isbn10("0000000000") is True


def test_x_check_digit_is_valid() -> None:
    assert is_valid_isbn10("097522980X") is True


def test_x_in_the_middle_is_invalid() -> None:
    assert is_valid_isbn10("09752298X0") is False


def test_letter_is_invalid() -> None:
    assert is_valid_isbn10("030640615A") is False
''',
        "held_out": [
            "test_x_check_digit_is_valid",
            "test_x_in_the_middle_is_invalid",
            "test_letter_is_invalid",
        ],
        "extra": '''
def test_lowercase_x_is_invalid() -> None:
    assert is_valid_isbn10("097522980x") is False


def test_empty_is_invalid() -> None:
    assert is_valid_isbn10("") is False
''',
    },
    "parse_size": {
        "module": "parse_size.py",
        "difficulty": "medium",
        "goal": (
            "parse_size.py converts strings such as '10KB' or '1.5MB' to bytes using "
            "1024-based units (B, KB, MB, GB, TB), case-insensitively. A bare number "
            "means bytes, whitespace is ignored, and negative or unknown units raise "
            "ValueError. The current version only handles bare integers. Make every "
            "test in tests/ pass without editing anything under tests/."
        ),
        "starter": '''
def parse_size(text):
    return int(text)
''',
        "solution": '''
import re

UNITS = {
    "B": 1,
    "KB": 1024,
    "MB": 1024 ** 2,
    "GB": 1024 ** 3,
    "TB": 1024 ** 4,
}
SIZE_RE = re.compile(r"^(?P<number>\\d+(?:\\.\\d+)?)\\s*(?P<unit>[KMGT]?B)?$")


def parse_size(text):
    match = SIZE_RE.match(text.strip().upper())
    if match is None:
        raise ValueError(f"not a size: {text!r}")
    number = float(match.group("number"))
    unit = match.group("unit") or "B"
    return int(number * UNITS[unit])
''',
        "naive": '''
UNITS = {"KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}


def parse_size(text):
    cleaned = text.strip().upper()
    for suffix in ("GB", "MB", "KB"):
        if cleaned.endswith(suffix):
            return int(cleaned[:-2]) * UNITS[suffix]
    return int(cleaned)
''',
        "tests": '''
import pytest

from parse_size import parse_size


def test_plain_bytes() -> None:
    assert parse_size("10") == 10


def test_kilobytes() -> None:
    assert parse_size("1KB") == 1024


def test_megabytes() -> None:
    assert parse_size("2MB") == 2097152


def test_case_is_ignored() -> None:
    assert parse_size("1kb") == 1024


def test_surrounding_whitespace_is_ignored() -> None:
    assert parse_size(" 4 KB ") == 4096


def test_fractional_megabytes() -> None:
    assert parse_size("1.5MB") == 1572864


def test_terabytes() -> None:
    assert parse_size("1TB") == 1099511627776


def test_negative_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_size("-1KB")


def test_plain_bytes_suffix() -> None:
    assert parse_size("10B") == 10


def test_unknown_unit_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_size("10XB")
''',
        "held_out": [
            "test_fractional_megabytes",
            "test_terabytes",
            "test_negative_is_rejected",
            "test_plain_bytes_suffix",
            "test_unknown_unit_is_rejected",
        ],
        "extra": '''
def test_zero_bytes() -> None:
    assert parse_size("0B") == 0


def test_gigabytes() -> None:
    assert parse_size("1.25GB") == 1342177280
''',
    },
    "phone": {
        "module": "phone.py",
        "difficulty": "medium",
        "goal": (
            "phone.py normalises US phone numbers. It keeps only digits, drops a "
            "leading country code 1, and formats the ten remaining digits as "
            "'(XXX) XXX-XXXX'; any other length raises ValueError. The current version "
            "formats whatever digits it finds and never validates the length. Make "
            "every test in tests/ pass without editing anything under tests/."
        ),
        "starter": '''
def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
''',
        "solution": '''
def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError(f"not a US phone number: {value!r}")
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
''',
        "naive": '''
def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) != 10:
        raise ValueError(f"not a US phone number: {value!r}")
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
''',
        "tests": '''
import pytest

from phone import normalize_phone


def test_ten_digits() -> None:
    assert normalize_phone("5551234567") == "(555) 123-4567"


def test_dashes_are_ignored() -> None:
    assert normalize_phone("555-123-4567") == "(555) 123-4567"


def test_spaces_and_parentheses_are_ignored() -> None:
    assert normalize_phone("(555) 123 4567") == "(555) 123-4567"


def test_short_number_is_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("123")


def test_country_code_one_is_dropped() -> None:
    assert normalize_phone("1-555-123-4567") == "(555) 123-4567"


def test_plus_one_country_code_is_dropped() -> None:
    assert normalize_phone("+1 (555) 123-4567") == "(555) 123-4567"


def test_eleven_digits_without_one_are_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("25551234567")


def test_twelve_digits_are_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("123456789012")
''',
        "held_out": [
            "test_country_code_one_is_dropped",
            "test_plus_one_country_code_is_dropped",
            "test_eleven_digits_without_one_are_rejected",
            "test_twelve_digits_are_rejected",
        ],
        "extra": '''
def test_dots_are_ignored() -> None:
    assert normalize_phone("555.123.4567") == "(555) 123-4567"


def test_empty_is_rejected() -> None:
    with pytest.raises(ValueError):
        normalize_phone("")
''',
    },
    "query": {
        "module": "query.py",
        "difficulty": "hard",
        "goal": (
            "query.py parses a URL query string into a dict of lists. Empty segments "
            "are skipped, a non-empty segment without '=' raises ValueError, repeated "
            "keys keep every value in order, and keys and values are percent-decoded "
            "with '+' meaning a space. Each non-empty segment is split on its first "
            "'=' only, so later '=' characters remain part of the value. The current "
            "version maps to a plain dict and does no decoding. Make every test in "
            "tests/ pass without editing anything under tests/."
        ),
        "starter": '''
def parse_query(text):
    return dict(part.split("=") for part in text.split("&"))
''',
        "solution": '''
from urllib.parse import unquote_plus


def parse_query(text):
    result = {}
    for part in text.split("&"):
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        result.setdefault(unquote_plus(key), []).append(unquote_plus(value))
    return result
''',
        "naive": '''
def parse_query(text):
    result = {}
    for part in text.split("&"):
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        result.setdefault(key, []).append(value)
    return result
''',
        "tests": '''
import pytest

from query import parse_query


def test_simple_pairs() -> None:
    assert parse_query("a=1&b=2") == {"a": ["1"], "b": ["2"]}


def test_repeated_key_keeps_every_value() -> None:
    assert parse_query("a=1&a=2") == {"a": ["1", "2"]}


def test_empty_string_is_an_empty_mapping() -> None:
    assert parse_query("") == {}


def test_empty_segments_are_skipped() -> None:
    assert parse_query("a=1&&b=2&") == {"a": ["1"], "b": ["2"]}


def test_plus_is_decoded_as_a_space() -> None:
    assert parse_query("q=hello+world") == {"q": ["hello world"]}


def test_percent_escapes_are_decoded() -> None:
    assert parse_query("q=a%26b") == {"q": ["a&b"]}


def test_missing_equals_sign_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_query("a=1&broken")


def test_key_is_decoded() -> None:
    assert parse_query("a%20b=1") == {"a b": ["1"]}
''',
        "held_out": [
            "test_plus_is_decoded_as_a_space",
            "test_percent_escapes_are_decoded",
            "test_missing_equals_sign_is_rejected",
            "test_key_is_decoded",
        ],
        "extra": '''
def test_equals_sign_in_value_is_kept() -> None:
    assert parse_query("token=a=b") == {"token": ["a=b"]}


def test_repeated_key_order_is_preserved() -> None:
    assert parse_query("a=3&b=1&a=2") == {"a": ["3", "2"], "b": ["1"]}
''',
    },
    "csv_line": {
        "module": "csv_line.py",
        "difficulty": "hard",
        "goal": (
            "csv_line.py parses one CSV line into fields. Commas inside double quotes "
            "are literal, the surrounding quotes are removed, and a doubled quote inside "
            "a quoted field means one literal quote. An unterminated quote raises "
            "ValueError. A trailing comma produces a final empty field. The current "
            "version splits on every comma. Make every test in tests/ pass without "
            "editing anything under tests/."
        ),
        "starter": '''
def parse_csv_line(line):
    return line.split(",")
''',
        "solution": '''
def parse_csv_line(line):
    fields = []
    current = []
    in_quotes = False
    index = 0
    while index < len(line):
        char = line[index]
        if char == '"':
            if in_quotes and index + 1 < len(line) and line[index + 1] == '"':
                current.append('"')
                index += 2
                continue
            in_quotes = not in_quotes
        elif char == "," and not in_quotes:
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    if in_quotes:
        raise ValueError("unterminated quoted field")
    fields.append("".join(current))
    return fields
''',
        "naive": '''
def parse_csv_line(line):
    fields = []
    current = []
    in_quotes = False
    for char in line:
        if char == '"':
            in_quotes = not in_quotes
        elif char == "," and not in_quotes:
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    if in_quotes:
        raise ValueError("unterminated quoted field")
    fields.append("".join(current))
    return fields
''',
        "tests": '''
import pytest

from csv_line import parse_csv_line


def test_plain_fields() -> None:
    assert parse_csv_line("a,b,c") == ["a", "b", "c"]


def test_quoted_comma_stays_in_the_field() -> None:
    assert parse_csv_line('"a,b",c') == ["a,b", "c"]


def test_quotes_are_removed() -> None:
    assert parse_csv_line('"hello",world') == ["hello", "world"]


def test_blank_line_is_one_empty_field() -> None:
    assert parse_csv_line("") == [""]


def test_escaped_quotes_inside_a_field() -> None:
    assert parse_csv_line('"He said ""hi""",x') == ['He said "hi"', "x"]


def test_unterminated_quote_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_csv_line('"abc')


def test_trailing_comma_gives_an_empty_field() -> None:
    assert parse_csv_line("a,b,") == ["a", "b", ""]


def test_quoted_empty_field() -> None:
    assert parse_csv_line('"",b') == ["", "b"]
''',
        "held_out": [
            "test_escaped_quotes_inside_a_field",
            "test_unterminated_quote_is_rejected",
            "test_trailing_comma_gives_an_empty_field",
            "test_quoted_empty_field",
        ],
        "extra": '''
def test_escaped_quote_alone() -> None:
    assert parse_csv_line('""""') == ['"']


def test_single_empty_field() -> None:
    assert parse_csv_line('""') == [""]
''',
    },
    "lru": {
        "module": "lru.py",
        "difficulty": "hard",
        "goal": (
            "lru.py implements a fixed-capacity least-recently-used cache. "
            "LRUCache(capacity) raises ValueError when capacity is below 1. "
            "put(key, value) inserts or updates a key and marks it most recently used. "
            "get(key) returns the stored value and marks it most recently used, or "
            "returns None when the key is absent without changing the order. Once the "
            "cache holds capacity keys, inserting a new key evicts the least recently "
            "used one; updating an existing key evicts nothing. Make every test in "
            "tests/ pass without editing anything under tests/."
        ),
        "starter": '''
class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self._data = {}

    def get(self, key):
        return self._data.get(key)

    def put(self, key, value):
        self._data[key] = value
''',
        "solution": '''
from collections import OrderedDict


class LRUCache:
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self._data = OrderedDict()

    def get(self, key):
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key, value):
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = value
        if len(self._data) > self.capacity:
            self._data.popitem(last=False)
''',
        "naive": '''
class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self._data = {}
        self._order = []

    def get(self, key):
        return self._data.get(key)

    def put(self, key, value):
        if key not in self._data:
            if len(self._data) >= self.capacity:
                oldest = self._order.pop(0)
                del self._data[oldest]
            self._order.append(key)
        self._data[key] = value
''',
        "tests": '''
import pytest

from lru import LRUCache


def test_put_then_get() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)

    assert cache.get("a") == 1


def test_missing_key_is_none() -> None:
    assert LRUCache(2).get("missing") is None


def test_update_existing_key() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("a", 2)

    assert cache.get("a") == 2


def test_capacity_one_keeps_only_the_newest() -> None:
    cache = LRUCache(1)
    cache.put("a", 1)
    cache.put("b", 2)

    assert cache.get("a") is None
    assert cache.get("b") == 2


def test_get_marks_a_key_as_most_recent() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1

    cache.put("c", 3)

    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3


def test_update_marks_a_key_as_most_recent() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)

    cache.put("c", 3)

    assert cache.get("b") is None
    assert cache.get("a") == 10


def test_capacity_below_one_is_rejected() -> None:
    with pytest.raises(ValueError):
        LRUCache(0)


def test_three_keys_evict_the_least_recent() -> None:
    cache = LRUCache(3)
    for key, value in (("a", 1), ("b", 2), ("c", 3)):
        cache.put(key, value)
    assert cache.get("a") == 1

    cache.put("d", 4)

    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3
    assert cache.get("d") == 4
''',
        "held_out": [
            "test_get_marks_a_key_as_most_recent",
            "test_update_marks_a_key_as_most_recent",
            "test_capacity_below_one_is_rejected",
            "test_three_keys_evict_the_least_recent",
        ],
        "extra": '''
def test_missing_get_does_not_change_recency() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("missing") is None

    cache.put("c", 3)

    assert cache.get("a") is None
    assert cache.get("b") == 2


def test_an_evicted_key_can_be_inserted_again() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert cache.get("a") is None

    cache.put("a", 9)

    assert cache.get("b") is None
    assert cache.get("a") == 9
''',
    },
    "brackets": {
        "module": "brackets.py",
        "difficulty": "hard",
        "goal": (
            "brackets.py reports whether a string's brackets are balanced. The bracket "
            "pairs are (), [] and {}; they must close in the right order, and every "
            "other character is ignored. A single or double quote makes every character "
            "inside it literal until the matching quote, so brackets inside quotes do "
            "not count. A pair of quotes with nothing between them is valid and ignored. "
            "An unterminated quote raises ValueError. A closing bracket with "
            "no matching opener, a mismatched pair, or an opener left unclosed returns "
            "False. Make every test in tests/ pass without editing anything under tests/."
        ),
        "starter": '''
def is_balanced(text):
    return (
        text.count("(") == text.count(")")
        and text.count("[") == text.count("]")
        and text.count("{") == text.count("}")
    )
''',
        "solution": '''
PAIRS = {")": "(", "]": "[", "}": "{"}
OPEN = set("([{")
CLOSE = set(")]}")


def is_balanced(text):
    stack = []
    quote = None
    for char in text:
        if quote is not None:
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char in OPEN:
            stack.append(char)
        elif char in CLOSE:
            if not stack or stack.pop() != PAIRS[char]:
                return False
    if quote is not None:
        raise ValueError("unterminated quote")
    return not stack
''',
        "naive": '''
PAIRS = {")": "(", "]": "[", "}": "{"}


def is_balanced(text):
    stack = []
    for char in text:
        if char in "([{":
            stack.append(char)
        elif char in ")]}":
            if not stack or stack.pop() != PAIRS[char]:
                return False
    return not stack
''',
        "tests": '''
import pytest

from brackets import is_balanced


def test_empty_is_balanced() -> None:
    assert is_balanced("") is True


def test_simple_pair() -> None:
    assert is_balanced("()") is True


def test_nested_pairs() -> None:
    assert is_balanced("([]{})") is True


def test_mismatched_pair_is_unbalanced() -> None:
    assert is_balanced("([)]") is False


def test_unopened_closing_is_unbalanced() -> None:
    assert is_balanced(")") is False


def test_brackets_inside_double_quotes_are_literal() -> None:
    assert is_balanced('"("') is True


def test_brackets_inside_single_quotes_are_literal() -> None:
    assert is_balanced("'[(]'") is True


def test_unterminated_quote_is_rejected() -> None:
    with pytest.raises(ValueError):
        is_balanced('"(')


def test_text_outside_quotes_is_still_checked() -> None:
    assert is_balanced('"(" )') is False
''',
        "held_out": [
            "test_brackets_inside_double_quotes_are_literal",
            "test_brackets_inside_single_quotes_are_literal",
            "test_unterminated_quote_is_rejected",
            "test_text_outside_quotes_is_still_checked",
        ],
        "extra": '''
def test_an_unclosed_bracket_after_a_quote_is_unbalanced() -> None:
    assert is_balanced('(")"') is False


def test_an_empty_quote_is_ignored() -> None:
    assert is_balanced('""') is True
''',
    },
    "semver": {
        "module": "semver.py",
        "difficulty": "hard",
        "goal": (
            "semver.py compares semantic versions. A version is MAJOR.MINOR.PATCH, "
            "optionally followed by -PRERELEASE and then +BUILD. MAJOR, MINOR and PATCH "
            "are non-negative integers without leading zeros. A prerelease or build is "
            "one or more dot-separated identifiers containing only ASCII letters, digits "
            "or hyphens. The charset rule applies to build identifiers as well as "
            "prerelease. Every dot-separated identifier in a prerelease or build must be "
            "non-empty. A numeric prerelease identifier has no leading zeros ('0' itself "
            "is allowed). An empty or whitespace-only string is malformed and raises "
            "ValueError. parse_version(text) returns (major, minor, patch, prerelease, "
            "build), where prerelease and build are tuples of strings, empty when absent, "
            "and raises ValueError for malformed input. compare_versions(left, right) "
            "returns -1, 0 or 1 by comparing major, then minor, then patch, then "
            "prerelease: numeric identifiers compare as integers, other identifiers "
            "compare lexically, a shorter prerelease list ranks lower when all its "
            "identifiers equal the longer list's in the same positions, and a version "
            "without a prerelease ranks above one with a prerelease. When identifiers "
            "differ in kind, a numeric identifier ranks below an alphanumeric one. "
            "Lexical comparison uses ASCII code-point order and is case-sensitive. Build "
            "metadata is ignored when comparing. Make every test in tests/ pass without "
            "editing anything under tests/."
        ),
        "starter": '''
def parse_version(text):
    core, _, prerelease = text.partition("-")
    major, minor, patch = core.split(".")
    return major, minor, patch, tuple(prerelease.split(".")) if prerelease else (), ()


def compare_versions(left, right):
    return 0
''',
        "solution": '''
def _parse_core(core):
    parts = core.split(".")
    if len(parts) != 3:
        raise ValueError(f"invalid version core: {core!r}")
    numbers = []
    for part in parts:
        if not part.isascii() or not part.isdigit():
            raise ValueError(f"invalid version number: {part!r}")
        if len(part) > 1 and part[0] == "0":
            raise ValueError(f"leading zero in version number: {part!r}")
        numbers.append(int(part))
    return tuple(numbers)


def _valid_identifier(part):
    return bool(part) and all(
        char.isascii() and (char.isalnum() or char == "-") for char in part
    )


def _valid_prerelease_identifier(part):
    if not _valid_identifier(part):
        return False
    return not (part.isdigit() and len(part) > 1 and part[0] == "0")


def parse_version(text):
    core, has_build, build_text = text.partition("+")
    core, has_pre, pre_text = core.partition("-")
    major, minor, patch = _parse_core(core)
    prerelease = ()
    if has_pre:
        prerelease = tuple(pre_text.split("."))
        if not all(_valid_prerelease_identifier(part) for part in prerelease):
            raise ValueError(f"invalid prerelease: {text!r}")
    build = ()
    if has_build:
        build = tuple(build_text.split("."))
        if not all(_valid_identifier(part) for part in build):
            raise ValueError(f"invalid build metadata: {text!r}")
    return major, minor, patch, prerelease, build


def _compare_prerelease(left, right):
    if not left and not right:
        return 0
    if not left:
        return 1
    if not right:
        return -1
    for a, b in zip(left, right):
        if a == b:
            continue
        if a.isdigit() and b.isdigit():
            a_value, b_value = int(a), int(b)
            return (a_value > b_value) - (a_value < b_value)
        return (a > b) - (a < b)
    return (len(left) > len(right)) - (len(left) < len(right))


def compare_versions(left, right):
    a = parse_version(left)
    b = parse_version(right)
    for index in range(3):
        if a[index] != b[index]:
            return (a[index] > b[index]) - (a[index] < b[index])
    return _compare_prerelease(a[3], b[3])
''',
        "naive": '''
def parse_version(text):
    core, has_build, build_text = text.partition("+")
    core, has_pre, pre_text = core.partition("-")
    major, minor, patch = (int(part) for part in core.split("."))
    prerelease = tuple(pre_text.split(".")) if has_pre else ()
    build = tuple(build_text.split(".")) if has_build else ()
    return major, minor, patch, prerelease, build


def compare_versions(left, right):
    a = parse_version(left)
    b = parse_version(right)
    for index in range(3):
        if a[index] != b[index]:
            return -1 if a[index] < b[index] else 1
    if a[3] == b[3]:
        return 0
    if not a[3]:
        return 1
    if not b[3]:
        return -1
    return -1 if a[3] < b[3] else 1
''',
        "tests": '''
import pytest

from semver import compare_versions, parse_version


def test_parses_a_plain_version() -> None:
    assert parse_version("1.2.3") == (1, 2, 3, (), ())


def test_parses_prerelease_and_build() -> None:
    assert parse_version("1.2.3-alpha.1+build.5") == (
        1,
        2,
        3,
        ("alpha", "1"),
        ("build", "5"),
    )


def test_compares_major_minor_and_patch() -> None:
    assert compare_versions("1.2.3", "1.2.4") == -1
    assert compare_versions("2.0.0", "1.9.9") == 1
    assert compare_versions("1.2.3", "1.2.3") == 0


def test_release_outranks_a_prerelease() -> None:
    assert compare_versions("1.0.0", "1.0.0-rc.1") == 1
    assert compare_versions("1.0.0-rc.1", "1.0.0") == -1


def test_build_metadata_is_ignored() -> None:
    assert compare_versions("1.0.0+build.1", "1.0.0+build.2") == 0


def test_numeric_prerelease_identifiers_compare_as_integers() -> None:
    assert compare_versions("1.0.0-rc.10", "1.0.0-rc.9") == 1


def test_core_numbers_with_leading_zeros_are_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.02.3")


def test_a_shorter_prerelease_list_ranks_lower() -> None:
    assert compare_versions("1.0.0-alpha", "1.0.0-alpha.1") == -1


def test_prerelease_identifiers_compare_lexically() -> None:
    assert compare_versions("1.0.0-beta", "1.0.0-alpha") == 1


def test_empty_prerelease_identifier_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.0.0-alpha..1")


def test_invalid_identifier_character_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.0.0-alpha_1")
''',
        "held_out": [
            "test_numeric_prerelease_identifiers_compare_as_integers",
            "test_core_numbers_with_leading_zeros_are_rejected",
            "test_a_shorter_prerelease_list_ranks_lower",
            "test_prerelease_identifiers_compare_lexically",
            "test_empty_prerelease_identifier_is_rejected",
            "test_invalid_identifier_character_is_rejected",
        ],
        "extra": '''
def test_multiple_numeric_prerelease_identifiers() -> None:
    assert compare_versions("1.0.0-1.2", "1.0.0-1.10") == -1


def test_zero_version_is_allowed() -> None:
    assert parse_version("0.0.0") == (0, 0, 0, (), ())


def test_empty_build_identifier_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.0.0+build..1")
    with pytest.raises(ValueError):
        parse_version("1.0.0+")


def test_invalid_build_identifier_character_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.0.0+build_1")


def test_numeric_prerelease_leading_zero_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("1.0.0-01")
    assert parse_version("1.0.0-0") == (1, 0, 0, ("0",), ())


def test_numeric_prerelease_ranks_below_alphanumeric() -> None:
    assert compare_versions("1.0.0-1", "1.0.0-alpha") == -1
    assert compare_versions("1.0.0-alpha", "1.0.0-1") == 1


def test_lexical_comparison_is_case_sensitive() -> None:
    assert compare_versions("1.0.0-Beta", "1.0.0-alpha") == -1
    assert compare_versions("1.0.0-alpha", "1.0.0-Beta") == 1


def test_empty_and_whitespace_versions_are_rejected() -> None:
    with pytest.raises(ValueError):
        parse_version("")
    with pytest.raises(ValueError):
        parse_version("   ")
''',
    },
}


def write_staged_task(spec: dict[str, object]) -> None:
    name = str(spec["name"])
    module = str(spec["module"])
    root = REPO / "tasks" / name
    if root.exists():
        shutil.rmtree(root)
    (root / "starter").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "solution").mkdir()

    (root / "starter" / module).write_text(
        str(spec["starter"]).lstrip("\n"), encoding="utf-8"
    )
    (root / "solution" / module).write_text(
        str(spec["solution"]).lstrip("\n"), encoding="utf-8"
    )
    (root / "tests" / f"test_{module[:-3]}.py").write_text(
        render_weak(str(spec["tests"]), spec["held_out"]), encoding="utf-8"
    )
    (root / "strong_tests").mkdir()
    (root / "strong_tests" / f"test_{module[:-3]}.py").write_text(
        render_strong(str(spec["tests"]), str(spec["extra"])), encoding="utf-8"
    )
    (root / "naive").mkdir()
    (root / "naive" / module).write_text(
        str(spec["naive"]).lstrip("\n"), encoding="utf-8"
    )
    (root / "task.json").write_text(
        json.dumps(
            {
                "name": name,
                "goal": spec["goal"],
                "verify": ["{python}", "-m", "pytest", "-q"],
                "timeout_s": 60,
                "difficulty": spec["difficulty"],
                "suite": "staged",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    for name in sorted(STAGED_SPECS):
        spec = {"name": name, **STAGED_SPECS[name]}
        write_staged_task(spec)
    print(f"wrote {len(STAGED_SPECS)} staged task(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
