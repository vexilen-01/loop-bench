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
