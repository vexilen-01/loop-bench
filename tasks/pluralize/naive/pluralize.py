def pluralize(count, word):
    suffix = "" if count in (0, 1) else "s"
    return f"{count} {word}{suffix}"
