PAIRS = {")": "(", "]": "[", "}": "{"}
OPEN = set("([{")
CLOSE = set(")]}")


def is_balanced(text):
    stack = []
    quote = None
    for char in text:
        if quote is not None:
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char in OPEN:
            stack.append(char)
        elif char in CLOSE:
            if not stack or stack.pop() != PAIRS[char]:
                return False
    if quote is not None:
        raise ValueError("unterminated quote")
    return not stack
