def parse_query(text):
    result = {}
    for part in text.split("&"):
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        result.setdefault(key, []).append(value)
    return result
