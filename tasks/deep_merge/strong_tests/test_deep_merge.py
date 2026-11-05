# HELD-OUT-STRONG-TEST

from deep_merge import merge


def test_combines_top_level_keys() -> None:
    assert merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_extra_wins_for_plain_values() -> None:
    assert merge({"a": 1}, {"a": 9}) == {"a": 9}


def test_nested_dictionaries_are_merged_not_replaced() -> None:
    base = {"user": {"name": "Ada", "role": "user"}}
    extra = {"user": {"role": "admin"}}

    assert merge(base, extra) == {"user": {"name": "Ada", "role": "admin"}}


def test_the_first_input_is_not_changed() -> None:
    base = {"user": {"name": "Ada"}, "tags": ["a"]}
    merge(base, {"user": {"role": "admin"}, "tags": ["b"]})

    assert base == {"user": {"name": "Ada"}, "tags": ["a"]}


def test_the_second_input_is_not_changed() -> None:
    extra = {"user": {"role": "admin"}}
    result = merge({"user": {"name": "Ada"}}, extra)
    result["user"]["role"] = "owner"

    assert extra == {"user": {"role": "admin"}}


def test_modifying_the_result_does_not_reach_back_into_the_inputs() -> None:
    base = {"user": {"name": "Ada"}}
    result = merge(base, {})
    result["user"]["name"] = "Grace"

    assert base == {"user": {"name": "Ada"}}


def test_empty_extra_returns_a_separate_copy() -> None:
    base = {"a": 1}
    result = merge(base, {})
    result["a"] = 2

    assert base == {"a": 1}
        

# --- strong-only checks (held out) ---

def test_deeply_nested_dictionaries_are_merged() -> None:
    base = {"a": {"b": {"x": 1, "y": 2}}}
    extra = {"a": {"b": {"y": 3, "z": 4}}}

    assert merge(base, extra) == {"a": {"b": {"x": 1, "y": 3, "z": 4}}}


def test_lists_are_copied_not_shared() -> None:
    extra = {"tags": ["c"]}
    result = merge({"tags": ["a", "b"]}, extra)
    result["tags"].append("d")

    assert extra == {"tags": ["c"]}
