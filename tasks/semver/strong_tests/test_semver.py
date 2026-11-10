# HELD-OUT-STRONG-TEST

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

# --- strong-only checks (held out) ---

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
