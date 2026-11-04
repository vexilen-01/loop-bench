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
    index = 0
    while index < len(text):
        char = text[index]
        index += 1
        digits = ""
        while index < len(text) and text[index].isdigit():
            digits += text[index]
            index += 1
        result.append(char * int(digits))
    return "".join(result)
