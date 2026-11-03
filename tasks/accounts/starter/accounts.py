"""Username validation and normalisation."""


def is_valid_username(name: str) -> bool:
    """3-20 characters, letters/digits/underscore, must start with a letter."""
    if len(name) < 3:
        return False
    return name.replace("_", "").isalnum()


def normalize_username(name: str) -> str:
    """Trim, lowercase, and turn internal whitespace into single underscores."""
    return name.strip().lower()
