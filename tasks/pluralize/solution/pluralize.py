def pluralize(count, word):
    suffix = "" if count == 1 else "s"
    return f"{count} {word}{suffix}"
