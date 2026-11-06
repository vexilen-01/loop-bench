def parse_query(text):
    return dict(part.split("=") for part in text.split("&"))
