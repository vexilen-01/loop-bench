"""Generate the eight staged benchmark tasks.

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
            "whitespace and hyphens and ignoring extra separators. The current version "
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
            "with '+' meaning a space. The current version maps to a plain dict and does "
            "no decoding. Make every test in tests/ pass without editing anything under "
            "tests/."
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
            "ValueError. The current version splits on every comma. Make every test in "
            "tests/ pass without editing anything under tests/."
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
