import re

UNITS = {
    "B": 1,
    "KB": 1024,
    "MB": 1024 ** 2,
    "GB": 1024 ** 3,
    "TB": 1024 ** 4,
}
SIZE_RE = re.compile(r"^(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>[KMGT]?B)?$")


def parse_size(text):
    match = SIZE_RE.match(text.strip().upper())
    if match is None:
        raise ValueError(f"not a size: {text!r}")
    number = float(match.group("number"))
    unit = match.group("unit") or "B"
    return int(number * UNITS[unit])
