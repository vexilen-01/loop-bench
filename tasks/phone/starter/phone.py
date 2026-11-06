def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
