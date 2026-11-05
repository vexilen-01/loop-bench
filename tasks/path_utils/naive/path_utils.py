def normalize(path):
    parts = [part for part in path.split("/") if part != ""]
    prefix = "/" if path.startswith("/") else ""
    return prefix + "/".join(parts)
