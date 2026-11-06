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
