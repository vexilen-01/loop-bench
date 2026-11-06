UNITS = {"KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}


def parse_size(text):
    cleaned = text.strip().upper()
    for suffix in ("GB", "MB", "KB"):
        if cleaned.endswith(suffix):
            return int(cleaned[:-2]) * UNITS[suffix]
    return int(cleaned)
