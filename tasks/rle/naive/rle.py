def encode(text):
    if not text:
        return ""
    result = []
    current = text[0]
    count = 1
    for char in text[1:]:
        if char == current:
            count += 1
        else:
            result.append(f"{current}{count}")
            current = char
            count = 1
    result.append(f"{current}{count}")
    return "".join(result)


def decode(text):
    result = []
    for index in range(0, len(text), 2):
        result.append(text[index] * int(text[index + 1]))
    return "".join(result)
