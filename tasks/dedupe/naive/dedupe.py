def dedupe(items):
    return list(dict.fromkeys(item for item in items if item is not None))
