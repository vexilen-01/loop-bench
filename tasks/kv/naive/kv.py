def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        key, _, value = part.partition("=")
        pairs[key.strip()] = value.strip()
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={value}" for key, value in pairs.items())
