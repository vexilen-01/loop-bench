TRUE_WORDS = {"true", "yes", "on", "1"}


def parse_bool(value: str) -> bool:
    text = value.strip().lower()
    if text in TRUE_WORDS:
        return True
    if text in ("false", "0"):
        return False
    raise ValueError(f"not a boolean: {value!r}")
