def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        key, _, value = part.partition("=")
        pairs[key] = value
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={value}" for key, value in pairs.items())
