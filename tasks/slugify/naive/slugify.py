import re


def slugify(text: str) -> str:
    lower = text.lower()
    return re.sub(r"[^a-z0-9_]+", "-", lower).strip("-")
