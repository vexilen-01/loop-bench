def count_vowels(text):
    if text.isupper():
        text = text.lower()
    return sum(1 for char in text if char in "aeiou")
