def parse_kv(text):
    pairs = {}
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        pairs[key.strip()] = value.strip()
    return pairs


def format_kv(pairs):
    return "; ".join(f"{key}={pairs[key]}" for key in sorted(pairs))
