def is_valid_username(name):
    return 3 <= len(name) <= 20 and name.replace("_", "").isalnum()


def normalize_username(name):
    return name.strip().lower().replace(" ", "_")
