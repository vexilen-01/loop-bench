"""Username validation and normalisation."""

import re

USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{2,19}$")


def is_valid_username(name: str) -> bool:
    """3-20 characters, letters/digits/underscore, must start with a letter."""
    return bool(USERNAME_RE.match(name))


def normalize_username(name: str) -> str:
    """Trim, lowercase, and turn internal whitespace into single underscores."""
    return "_".join(name.split()).lower()
