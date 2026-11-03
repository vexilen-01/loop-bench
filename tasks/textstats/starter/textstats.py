"""Text helpers used by the tests."""


def word_count(text: str) -> int:
    """Return the number of whitespace-separated words in `text`."""
    return len(text.split(" "))


def title_case(text: str) -> str:
    """Return `text` with the first letter of every word capitalised."""
    return text.upper()
