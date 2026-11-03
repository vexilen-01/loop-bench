from textstats import title_case, word_count


def test_counts_words() -> None:
    assert word_count("one two three") == 3


def test_ignores_extra_whitespace() -> None:
    assert word_count("  leading and trailing  ") == 3


def test_counts_tabs_and_newlines() -> None:
    assert word_count("a\tb\nc") == 3


def test_empty_text_has_no_words() -> None:
    assert word_count("") == 0


def test_title_case() -> None:
    assert title_case("hello world") == "Hello World"


def test_title_case_normalises_existing_capitals() -> None:
    assert title_case("tHE QUICK brown") == "The Quick Brown"
