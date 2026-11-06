import re


def initials(name):
    parts = [part for part in re.split(r"[\s-]+", name.strip()) if part]
    return "".join(part[0] for part in parts).upper()
