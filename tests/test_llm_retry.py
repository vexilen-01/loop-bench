from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config import Settings
from src.llm import (
    ChatResult,
    DailyCapExceeded,
    DailyTokenBudgetExceeded,
    DailyUsageTracker,
    LLMClient,
    LLMError,
)


class FakeHTTPError(Exception):
    """Duck-typed stand-in for an SDK error: has status_code, body and response.headers."""

    def __init__(
        self,
        status: int,
        *,
        headers: dict[str, str] | None = None,
        body: object | None = None,
    ) -> None:
        super().__init__(f"http {status}")
        self.status_code = status
        self.body = body
        self.response = SimpleNamespace(status_code=status, headers=headers or {})


class ScriptedBackend:
    name = "scripted"

    def __init__(self, *steps: object) -> None:
        self._steps = list(steps)
        self.calls: list[list[dict[str, str]]] = []

    def chat(self, messages, *, model, temperature, max_tokens):  # noqa: ANN001
        self.calls.append(list(messages))
        step = self._steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


def tracker_at(
    tmp_path: Path, *, cap: int = 200, token_cap: int | None = None
) -> DailyUsageTracker:
    return DailyUsageTracker(tmp_path / "requests.json", request_cap=cap, token_cap=token_cap)


def make_client(
    backend: ScriptedBackend,
    *,
    cap: int = 200,
    token_cap: int | None = None,
    max_attempts: int = 5,
    tracker: DailyUsageTracker | None = None,
    tmp_path: Path | None = None,
) -> tuple[LLMClient, list[float]]:
    settings = Settings(
        provider="gemini",
        model="test-model",
        api_key="test-key",
        base_url="http://example.invalid/v1",
        daily_request_cap=cap,
        daily_token_cap=token_cap,
    )
    if tracker is None:
        assert tmp_path is not None
        tracker = tracker_at(tmp_path, cap=cap, token_cap=token_cap)
    slept: list[float] = []
    client = LLMClient(
        settings,
        backend=backend,
        tracker=tracker,
        sleep=slept.append,
        max_attempts=max_attempts,
        base_delay=2.0,
        max_delay=60.0,
        jitter=0.0,
        rng=lambda a, b: a,
    )
    return client, slept


def test_retries_429_then_succeeds(tmp_path: Path) -> None:
    backend = ScriptedBackend(
        FakeHTTPError(429),
        FakeHTTPError(429),
        ChatResult("ok", prompt_tokens=5, completion_tokens=2),
    )
    client, slept = make_client(backend, tmp_path=tmp_path)

    response = client.chat([{"role": "user", "content": "hi"}])

    assert response.text == "ok"
    assert response.attempts == 3
    assert response.total_tokens == 7
    assert len(backend.calls) == 3
    # exponential backoff: 2s then 4s (jitter disabled for the test)
    assert slept == [2.0, 4.0]


def test_retries_5xx_and_network_errors(tmp_path: Path) -> None:
    backend = ScriptedBackend(FakeHTTPError(503), ConnectionError("reset"), ChatResult("ok"))
    client, slept = make_client(backend, tmp_path=tmp_path)

    assert client.chat([{"role": "user", "content": "hi"}]).attempts == 3
    assert len(slept) == 2


def test_does_not_retry_client_errors(tmp_path: Path) -> None:
    backend = ScriptedBackend(FakeHTTPError(400))
    client, slept = make_client(backend, tmp_path=tmp_path)

    with pytest.raises(LLMError):
        client.chat([{"role": "user", "content": "hi"}])

    assert len(backend.calls) == 1
    assert slept == []


def test_does_not_retry_unexpected_exceptions(tmp_path: Path) -> None:
    backend = ScriptedBackend(ValueError("bad payload"))
    client, slept = make_client(backend, tmp_path=tmp_path)

    with pytest.raises(LLMError):
        client.chat([{"role": "user", "content": "hi"}])

    assert len(backend.calls) == 1
    assert slept == []


def test_gives_up_after_max_attempts(tmp_path: Path) -> None:
    backend = ScriptedBackend(FakeHTTPError(429), FakeHTTPError(429), FakeHTTPError(429))
    client, slept = make_client(backend, max_attempts=3, tmp_path=tmp_path)

    with pytest.raises(LLMError, match="after 3 attempt"):
        client.chat([{"role": "user", "content": "hi"}])

    assert len(backend.calls) == 3
    assert len(slept) == 2


def test_honours_retry_after_header(tmp_path: Path) -> None:
    backend = ScriptedBackend(FakeHTTPError(429, headers={"retry-after": "7"}), ChatResult("ok"))
    client, slept = make_client(backend, tmp_path=tmp_path)

    client.chat([{"role": "user", "content": "hi"}])

    assert slept == [7.0]


def test_daily_cap_blocks_request_before_it_is_sent(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("never"))
    tracker = tracker_at(tmp_path, cap=1)
    tracker.reserve_request("gemini")
    client, _ = make_client(backend, cap=1, tracker=tracker)

    with pytest.raises(DailyCapExceeded):
        client.chat([{"role": "user", "content": "hi"}])

    assert backend.calls == []


def test_token_budget_blocks_request_before_it_is_sent(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("never"))
    tracker = tracker_at(tmp_path, token_cap=100)
    tracker.record_tokens("gemini", 80, 20)
    client, _ = make_client(backend, token_cap=100, tracker=tracker)

    with pytest.raises(DailyTokenBudgetExceeded):
        client.chat([{"role": "user", "content": "hi"}])

    assert backend.calls == []
    # a request that was never sent must not be counted
    assert tracker.usage("gemini").requests == 0


def test_successful_response_tokens_are_recorded(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path)
    backend = ScriptedBackend(ChatResult("ok", prompt_tokens=30, completion_tokens=12))
    client, _ = make_client(backend, tracker=tracker)

    client.chat([{"role": "user", "content": "hi"}])

    usage = tracker.usage("gemini")
    assert (usage.prompt_tokens, usage.completion_tokens) == (30, 12)
    assert usage.requests == 1


def test_failed_attempts_count_requests_but_do_not_record_tokens(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path)
    backend = ScriptedBackend(FakeHTTPError(503), ChatResult("ok", prompt_tokens=10, completion_tokens=1))
    client, _ = make_client(backend, tracker=tracker)

    client.chat([{"role": "user", "content": "hi"}])

    usage = tracker.usage("gemini")
    assert usage.requests == 2
    assert usage.total_tokens == 11


def test_sdk_level_retries_are_disabled(monkeypatch) -> None:  # noqa: ANN001
    """The SDK retries 429/5xx twice by default, which our counter cannot see."""
    captured: dict[str, object] = {}

    def fake_openai(**kwargs: object) -> object:
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("src.llm.openai.OpenAI", fake_openai)

    from src.llm import OpenAICompatBackend

    OpenAICompatBackend("key", "http://example.invalid/v1")

    assert captured["max_retries"] == 0


def test_retries_consume_the_daily_budget(tmp_path: Path) -> None:
    tracker = tracker_at(tmp_path, cap=5)
    backend = ScriptedBackend(FakeHTTPError(429), ChatResult("ok"))
    client, _ = make_client(backend, tracker=tracker)

    client.chat([{"role": "user", "content": "hi"}])

    assert tracker.usage("gemini").requests == 2


def test_daily_quota_429_is_not_retried(tmp_path: Path) -> None:
    """A per-day quota 429 cannot recover inside a run, so it must not burn retries."""
    backend = ScriptedBackend(
        FakeHTTPError(
            429,
            body={
                "error": {
                    "code": 429,
                    "message": "You exceeded your current quota, please check your plan and "
                    "billing details. Quota exceeded for metric: "
                    "generate_content_free_tier_requests, limit: 20, model: gemini-test",
                }
            },
        )
    )
    client, slept = make_client(backend, tmp_path=tmp_path)

    with pytest.raises(LLMError, match="quota is exhausted"):
        client.chat([{"role": "user", "content": "hi"}])

    assert len(backend.calls) == 1
    assert slept == []
    assert client.tracker.is_blocked("gemini")

    # the provider is remembered as blocked, so the next run fails without a request
    with pytest.raises(DailyCapExceeded):
        client.chat([{"role": "user", "content": "hi"}])
    assert len(backend.calls) == 1


def test_burst_429_is_still_retried(tmp_path: Path) -> None:
    backend = ScriptedBackend(
        FakeHTTPError(429, body={"error": {"message": "Too many requests per minute"}}),
        ChatResult("ok"),
    )
    client, slept = make_client(backend, tmp_path=tmp_path)

    assert client.chat([{"role": "user", "content": "hi"}]).attempts == 2
    assert len(slept) == 1
