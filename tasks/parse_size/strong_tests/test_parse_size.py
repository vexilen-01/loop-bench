# HELD-OUT-STRONG-TEST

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

# --- strong-only checks (held out) ---

def test_zero_bytes() -> None:
    assert parse_size("0B") == 0


def test_gigabytes() -> None:
    assert parse_size("1.25GB") == 1342177280
