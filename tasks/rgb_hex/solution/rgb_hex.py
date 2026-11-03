def hex_to_rgb(value):
    text = value.lstrip("#")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def rgb_to_hex(red, green, blue):
    return f"#{red:02x}{green:02x}{blue:02x}"
