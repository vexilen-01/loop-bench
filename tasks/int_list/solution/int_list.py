def parse_ints(text):
    numbers = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        numbers.append(int(part))
    return numbers
