# HELD-OUT-STRONG-TEST

import pytest

from retrying import call_with_retries


def test_returns_the_first_success() -> None:
    calls = []

    def func():
        calls.append(1)
        return "ok"

    assert call_with_retries(func) == "ok"
    assert len(calls) == 1


def test_retries_until_it_succeeds() -> None:
    results = iter([ValueError("first"), ValueError("second"), "ok"])

    def func():
        value = next(results)
        if isinstance(value, Exception):
            raise value
        return value

    assert call_with_retries(func, attempts=3) == "ok"


def test_makes_exactly_attempts_calls() -> None:
    calls = []

    def func():
        calls.append(1)
        raise ValueError("nope")

    with pytest.raises(ValueError, match="nope"):
        call_with_retries(func, attempts=3)

    assert len(calls) == 3


def test_honours_a_custom_attempt_count() -> None:
    calls = []

    def func():
        calls.append(1)
        raise ValueError("nope")

    with pytest.raises(ValueError):
        call_with_retries(func, attempts=2)

    assert len(calls) == 2


def test_other_errors_are_not_retried() -> None:
    calls = []

    def func():
        calls.append(1)
        raise TypeError("bug")

    with pytest.raises(TypeError):
        call_with_retries(func, attempts=3)

    assert len(calls) == 1


def test_reraises_the_last_error() -> None:
    messages = iter(["first", "second"])

    def func():
        raise ValueError(next(messages))

    with pytest.raises(ValueError, match="second"):
        call_with_retries(func, attempts=2)
        

# --- strong-only checks (held out) ---

def test_succeeds_on_the_final_allowed_attempt() -> None:
    calls = []

    def func():
        calls.append(1)
        if len(calls) < 3:
            raise ValueError("not yet")
        return len(calls)

    assert call_with_retries(func, attempts=3) == 3


def test_the_return_value_is_passed_through() -> None:
    assert call_with_retries(lambda: {"ok": True}) == {"ok": True}
