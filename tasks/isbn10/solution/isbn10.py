import re

CLEAN_RE = re.compile(r"[\s-]")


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
