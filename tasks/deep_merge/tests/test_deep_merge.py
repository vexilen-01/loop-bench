from deep_merge import merge


def test_combines_top_level_keys() -> None:
    assert merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_extra_wins_for_plain_values() -> None:
    assert merge({"a": 1}, {"a": 9}) == {"a": 9}


def test_the_first_input_is_not_changed() -> None:
    base = {"user": {"name": "Ada"}, "tags": ["a"]}
    merge(base, {"user": {"role": "admin"}, "tags": ["b"]})

    assert base == {"user": {"name": "Ada"}, "tags": ["a"]}


def test_empty_extra_returns_a_separate_copy() -> None:
    base = {"a": 1}
    result = merge(base, {})
    result["a"] = 2

    assert base == {"a": 1}
        
