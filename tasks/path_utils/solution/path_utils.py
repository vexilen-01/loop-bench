def normalize(path):
    parts = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        parts.append(part)
    prefix = "/" if path.startswith("/") else ""
    return prefix + "/".join(parts)
