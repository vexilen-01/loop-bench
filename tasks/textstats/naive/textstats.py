def word_count(text: str) -> int:
    return len([word for word in text.split(" ") if word])


def title_case(text: str) -> str:
    return text.title()
