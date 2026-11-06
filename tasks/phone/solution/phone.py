def normalize_phone(value):
    digits = "".join(char for char in value if char.isdigit())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        raise ValueError(f"not a US phone number: {value!r}")
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
