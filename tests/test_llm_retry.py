from __future__ import annotations

from datetime import date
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
    rpm: int | None = None,
    tpm: int | None = None,
    reply_token_reserve: int = 1_000,
    max_attempts: int = 5,
    tracker: DailyUsageTracker | None = None,
    tmp_path: Path | None = None,
    wall_clock=None,
) -> tuple[LLMClient, list[float]]:
    wall_clock = wall_clock or (lambda: 10_000.0)
    settings = Settings(
        provider="gemini",
        model="test-model",
        api_key="test-key",
        base_url="http://example.invalid/v1",
        daily_request_cap=cap,
        daily_token_cap=token_cap,
        requests_per_minute=rpm,
        tokens_per_minute=tpm,
    )
    if tracker is None:
        assert tmp_path is not None
        tracker = DailyUsageTracker(
            tmp_path / "requests.json",
            request_cap=cap,
            token_cap=token_cap,
            timestamp=wall_clock,
        )
    slept: list[float] = []
    client = LLMClient(
        settings,
        backend=backend,
        tracker=tracker,
        sleep=slept.append,
        wall_clock=wall_clock,
        reply_token_reserve=reply_token_reserve,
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


def test_pacing_waits_between_requests(tmp_path: Path) -> None:
    """At 60 rpm, a request 0.4s after the previous one waits another 0.6s."""
    path = tmp_path / "requests.json"
    tracker = DailyUsageTracker(
        path, request_cap=10, timestamp=lambda: 100.0, clock=lambda: date(2026, 11, 3)
    )
    tracker.reserve_request("gemini")
    backend = ScriptedBackend(ChatResult("ok"))
    client, slept = make_client(
        backend, tracker=tracker, rpm=60, wall_clock=lambda: 100.4
    )

    response = client.chat([{"role": "user", "content": "hi"}])

    assert slept == [pytest.approx(0.6)]
    assert client.throttle_waits == [pytest.approx(0.6)]
    assert response.throttle_wait_s == pytest.approx(0.6)
    assert response.token_wait_s == 0.0
    assert client.min_interval_s == 1.0


def test_no_pacing_without_an_rpm_limit(tmp_path: Path) -> None:
    tracker = DailyUsageTracker(
        tmp_path / "requests.json", request_cap=10, timestamp=lambda: 100.0
    )
    tracker.reserve_request("gemini")
    backend = ScriptedBackend(ChatResult("ok"))
    client, slept = make_client(backend, tracker=tracker, wall_clock=lambda: 100.0)

    client.chat([{"role": "user", "content": "hi"}])

    assert slept == []
    assert client.min_interval_s == 0.0


def test_pacing_applies_before_every_retry_attempt(tmp_path: Path) -> None:
    backend = ScriptedBackend(FakeHTTPError(503), ChatResult("ok"))
    client, slept = make_client(backend, rpm=60, tmp_path=tmp_path)

    client.chat([{"role": "user", "content": "hi"}])

    # first attempt: no previous request, so only the 2s backoff
    # second attempt: a request was just recorded, so the 1s pacing gap applies too
    assert slept == [2.0, pytest.approx(1.0)]
    assert client.delays == [2.0]
    assert client.throttle_waits == [pytest.approx(1.0)]


def test_rpm_comes_from_settings_when_not_overridden(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("ok"))
    client, _ = make_client(backend, rpm=30, tmp_path=tmp_path)

    assert client.requests_per_minute == 30
    assert client.min_interval_s == 2.0


def test_invalid_rpm_is_rejected(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("ok"))
    with pytest.raises(ValueError, match="requests_per_minute"):
        make_client(backend, rpm=0, tmp_path=tmp_path)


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


def test_waits_for_the_minute_window_before_exceeding_tpm(tmp_path: Path) -> None:
    """Groq counts prompt + reply tokens per minute; wait instead of earning a 429."""
    tracker = DailyUsageTracker(
        tmp_path / "requests.json",
        request_cap=10,
        timestamp=lambda: 100.0,
        clock=lambda: date(2026, 11, 3),
    )
    tracker.record_minute_tokens("gemini", 7_000, model="test-model")
    backend = ScriptedBackend(ChatResult("ok"))
    client, slept = make_client(
        backend, tracker=tracker, tpm=8_000, wall_clock=lambda: 100.5
    )

    response = client.chat([{"role": "user", "content": "hi"}])

    # 7000 used + estimated prompt/reply > 8000, so wait out the 60s window
    assert slept == [pytest.approx(59.5)]
    assert client.token_waits == [pytest.approx(59.5)]
    assert response.token_wait_s == pytest.approx(59.5)
    assert response.throttle_wait_s == 0.0
    assert response.model_latency_s >= 0.0
    assert len(backend.calls) == 1


def test_no_tpm_wait_when_the_window_has_room(tmp_path: Path) -> None:
    tracker = DailyUsageTracker(
        tmp_path / "requests.json",
        request_cap=10,
        timestamp=lambda: 100.0,
        clock=lambda: date(2026, 11, 3),
    )
    tracker.record_minute_tokens("gemini", 100, model="test-model")
    backend = ScriptedBackend(ChatResult("ok"))
    client, slept = make_client(
        backend, tracker=tracker, tpm=8_000, wall_clock=lambda: 100.5
    )

    client.chat([{"role": "user", "content": "hi"}])

    assert slept == []
    assert client.token_waits == []


def test_reply_tokens_are_reserved_before_the_daily_token_cap(tmp_path: Path) -> None:
    tracker = DailyUsageTracker(
        tmp_path / "requests.json", request_cap=10, token_cap=1_000
    )
    tracker.record_tokens("gemini", 100, 0, model="test-model")
    backend = ScriptedBackend(ChatResult("never"))
    client, slept = make_client(
        backend,
        token_cap=1_000,
        tracker=tracker,
        reply_token_reserve=1_000,
    )

    with pytest.raises(DailyTokenBudgetExceeded, match="leaving 1000 for the reply"):
        client.chat([{"role": "user", "content": "hi"}])

    assert backend.calls == []
    assert slept == []


def test_usage_is_recorded_under_the_model(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("ok", prompt_tokens=11, completion_tokens=4))
    client, _ = make_client(backend, tmp_path=tmp_path)

    client.chat([{"role": "user", "content": "hi"}])

    assert client.tracker.usage("gemini", "test-model").requests == 1
    assert client.tracker.usage("gemini", "test-model").total_tokens == 15
    assert client.tracker.usage("gemini", "another-model").requests == 0
    assert client.tracker.usage("gemini").requests == 1


def test_daily_429_blocks_only_the_model_that_hit_the_limit(tmp_path: Path) -> None:
    backend = ScriptedBackend(
        FakeHTTPError(
            429,
            body={
                "error": {
                    "message": "rate limit reached on tokens per day (TPD)",
                }
            },
        )
    )
    client, _ = make_client(backend, tmp_path=tmp_path)

    with pytest.raises(LLMError):
        client.chat([{"role": "user", "content": "hi"}])

    assert client.tracker.is_blocked("gemini", "test-model")
    assert not client.tracker.is_blocked("gemini", "another-model")
    client.tracker.reserve_request("gemini", "another-model")


def test_invalid_tpm_is_rejected(tmp_path: Path) -> None:
    backend = ScriptedBackend(ChatResult("ok"))
    with pytest.raises(ValueError, match="tokens_per_minute"):
        make_client(backend, tpm=0, tmp_path=tmp_path)
