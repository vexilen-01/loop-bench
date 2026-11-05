import pytest

from parse_bool import parse_bool


@pytest.mark.parametrize("text", ["true", "TRUE", "yes", "On", "1", " true "])
def test_truthy_spellings(text: str) -> None:
    assert parse_bool(text) is True


def test_unknown_values_are_rejected() -> None:
    with pytest.raises(ValueError):
        parse_bool("maybe")


def test_empty_string_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_bool("")
        
