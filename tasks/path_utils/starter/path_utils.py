def normalize(path):
    parts = [part for part in path.split("/") if part != ""]
    return "/".join(parts)
