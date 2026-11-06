def is_valid_isbn10(value):
    cleaned = value.replace("-", "").replace(" ", "")
    if len(cleaned) != 10:
        return False
    total = 0
    for index, char in enumerate(cleaned):
        total += (10 - index) * int(char)
    return total % 11 == 0
