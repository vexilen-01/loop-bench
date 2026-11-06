def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) != 10:
        raise ValueError(f"not a US phone number: {value!r}")
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
