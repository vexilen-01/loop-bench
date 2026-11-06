from urllib.parse import unquote_plus


def parse_query(text):
    result = {}
    for part in text.split("&"):
        if not part:
            continue
        key, separator, value = part.partition("=")
        if not separator:
            raise ValueError(f"missing '=' in {part!r}")
        result.setdefault(unquote_plus(key), []).append(unquote_plus(value))
    return result
