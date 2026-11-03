"""Thin LLM client: one chat request, retries with backoff, persisted daily cap.

The SDK is only used behind `ChatBackend`, so the retry/counter logic can be tested
without any network access, and an alternative SDK can be plugged in later.
"""

from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence

import openai

from src.config import REPO_ROOT, Settings, load_env, load_settings

RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504})
DEFAULT_COUNTER_PATH = REPO_ROOT / ".cache" / "requests.json"

# A 429 that says the *daily* allowance is gone never recovers within a run, so
# retrying it only burns more of a tiny free-tier budget.
DAILY_QUOTA_MARKERS = (
    "exceeded your current quota",
    "quota exceeded",
    "per day",
    "free_tier_requests",
    "generate_requests_per_model_per_day",
)


class DailyCapExceeded(RuntimeError):
    """Raised when today's request budget is already spent."""


class LLMError(RuntimeError):
    """Raised when a request cannot be completed after retries."""


@dataclass(frozen=True)
class ChatResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    attempts: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ChatBackend(Protocol):
    name: str

    def chat(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        model: str,
        temperature: float,
        max_tokens: int | None,
    ) -> ChatResult: ...


class OpenAICompatBackend:
    """Any OpenAI-compatible `/chat/completions` endpoint."""

    name = "openai-compatible"

    def __init__(self, api_key: str, base_url: str, client: object | None = None) -> None:
        # max_retries=0 is deliberate: the SDK retries 429/5xx twice by default,
        # which would send up to 3 HTTP requests per attempt behind our back and
        # make the persisted request counter undercount the real quota use.
        self._client = client or openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
            max_retries=0,
        )

    def chat(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        model: str,
        temperature: float,
        max_tokens: int | None,
    ) -> ChatResult:
        kwargs: dict[str, object] = {
            "model": model,
            "messages": list(messages),
            "temperature": temperature,
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        completion = self._client.chat.completions.create(**kwargs)
        text = completion.choices[0].message.content or ""
        usage = getattr(completion, "usage", None)
        return ChatResult(
            text=text,
            prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        )


@dataclass
class _CounterState:
    day: date
    providers: dict[str, int]
    blocked: list[str] = field(default_factory=list)


class DailyRequestCounter:
    """Persisted per-provider request counter, keyed by calendar day.

    Every HTTP attempt is counted (retries included), because retries are what
    actually consume a free-tier quota. A provider that reports its daily quota as
    exhausted is also marked blocked for the rest of the day, so later runs fail
    fast instead of probing the API again.
    """

    def __init__(
        self,
        path: Path | str | None = None,
        *,
        cap: int,
        clock: Callable[[], date] = date.today,
    ) -> None:
        self.path = Path(path) if path is not None else DEFAULT_COUNTER_PATH
        self.cap = cap
        self._clock = clock

    def used(self, provider: str) -> int:
        return self._read().providers.get(provider, 0)

    def remaining(self, provider: str) -> int:
        return max(0, self.cap - self.used(provider))

    def is_blocked(self, provider: str) -> bool:
        return provider in self._read().blocked

    def mark_exhausted(self, provider: str) -> None:
        """Remember that the provider says this provider's daily quota is gone."""
        state = self._read()
        if provider not in state.blocked:
            state.blocked.append(provider)
            self._write(state)

    def reserve(self, provider: str) -> int:
        """Count one request before it is sent, or raise `DailyCapExceeded`."""
        state = self._read()
        if provider in state.blocked:
            raise DailyCapExceeded(
                f"{provider} reported its daily quota as exhausted; not sending more "
                "requests today. Resume tomorrow or switch provider/model."
            )
        used = state.providers.get(provider, 0)
        if used >= self.cap:
            raise DailyCapExceeded(
                f"Daily request cap reached for {provider}: {used}/{self.cap} used today. "
                "Raise DAILY_REQUEST_CAP or resume tomorrow."
            )
        state.providers[provider] = used + 1
        self._write(state)
        return used + 1

    def _read(self) -> _CounterState:
        today = self._clock()
        if not self.path.exists():
            return _CounterState(day=today, providers={})
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            stored_day = date.fromisoformat(raw["date"])
            providers = {str(k): int(v) for k, v in raw.get("providers", {}).items()}
            blocked = [str(name) for name in raw.get("blocked", [])]
        except (OSError, ValueError, KeyError, TypeError):
            return _CounterState(day=today, providers={})
        if stored_day != today:
            return _CounterState(day=today, providers={})
        return _CounterState(day=today, providers=providers, blocked=blocked)

    def _write(self, state: _CounterState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "date": state.day.isoformat(),
            "providers": state.providers,
            "blocked": state.blocked,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)


def status_code_of(exc: BaseException) -> int | None:
    for attr in ("status_code", "http_status", "status"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(exc, "response", None)
    value = getattr(response, "status_code", None)
    return value if isinstance(value, int) else None


def is_retryable(exc: BaseException) -> bool:
    """Retry rate limits, server errors and transient network failures."""
    transient = (openai.APIConnectionError, openai.APITimeoutError, ConnectionError, TimeoutError)
    if isinstance(exc, transient):
        return True
    status = status_code_of(exc)
    if status is not None:
        return status in RETRYABLE_STATUS
    return False


def is_daily_quota_error(exc: BaseException) -> bool:
    """True when a 429 reports an exhausted *daily* allowance (not a burst limit)."""
    if status_code_of(exc) != 429:
        return False
    text = (provider_message(exc) or "").lower()
    return any(marker in text for marker in DAILY_QUOTA_MARKERS)


def retry_after_seconds(exc: BaseException) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    raw = None
    for key in ("retry-after", "Retry-After"):
        try:
            raw = headers.get(key)
        except AttributeError:
            raw = None
        if raw:
            break
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except (TypeError, ValueError):
        pass
    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


class LLMClient:
    """One chat request with retry/backoff and a daily request budget."""

    def __init__(
        self,
        settings: Settings,
        *,
        backend: ChatBackend | None = None,
        counter: DailyRequestCounter | None = None,
        sleep: Callable[[float], None] = time.sleep,
        max_attempts: int = 5,
        base_delay: float = 2.0,
        max_delay: float = 60.0,
        jitter: float = 0.25,
        rng: Callable[[float, float], float] = random.uniform,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        self.settings = settings
        self.backend = backend or OpenAICompatBackend(settings.api_key, settings.base_url)
        self.counter = counter or DailyRequestCounter(cap=settings.daily_request_cap)
        self._sleep = sleep
        self._rng = rng
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter = jitter
        self.delays: list[float] = []

    @classmethod
    def from_env(cls, dotenv_path: Path | None = None, **kwargs: object) -> "LLMClient":
        load_env(dotenv_path)
        return cls(load_settings(), **kwargs)  # type: ignore[arg-type]

    @property
    def provider(self) -> str:
        return self.settings.provider

    def chat(
        self,
        messages: Sequence[Mapping[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        last_error: BaseException | None = None
        started = time.perf_counter()

        for attempt in range(1, self.max_attempts + 1):
            self.counter.reserve(self.provider)
            try:
                result = self.backend.chat(
                    messages,
                    model=self.settings.model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except BaseException as exc:  # noqa: BLE001 - re-raised below
                last_error = exc
                if is_daily_quota_error(exc):
                    self.counter.mark_exhausted(self.provider)
                    raise LLMError(
                        f"{self.settings.provider} daily quota is exhausted "
                        f"({describe_error(exc)}). Requests used today: "
                        f"{self.counter.used(self.provider)}/{self.counter.cap}. "
                        "Wait for the quota to reset, or switch provider/model. Not retrying."
                    ) from exc
                if not is_retryable(exc) or attempt == self.max_attempts:
                    raise LLMError(
                        f"{self.settings.provider} request failed after {attempt} attempt(s): "
                        f"{type(exc).__name__}: {describe_error(exc)}"
                    ) from exc
                delay = self._delay_for(attempt, exc)
                self.delays.append(delay)
                self._sleep(delay)
                continue

            return LLMResponse(
                text=result.text,
                model=self.settings.model,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                latency_s=time.perf_counter() - started,
                attempts=attempt,
            )

        raise LLMError(f"Request failed: {last_error}")

    def _delay_for(self, attempt: int, exc: BaseException) -> float:
        delay = min(self.max_delay, self.base_delay * (2 ** (attempt - 1)))
        delay += self._rng(0.0, self.jitter * delay)
        hinted = retry_after_seconds(exc)
        if hinted is not None:
            delay = max(delay, min(hinted, self.max_delay))
        return delay


def describe_error(exc: BaseException) -> str:
    """Compact, redacted error description including the provider's own message."""
    parts: list[str] = []
    status = status_code_of(exc)
    if status is not None:
        parts.append(f"HTTP {status}")

    message = provider_message(exc)
    if message:
        parts.append(message)

    hinted = retry_after_seconds(exc)
    if hinted is not None:
        parts.append(f"retry-after {hinted:g}s")

    return " ".join(parts) if parts else _safe_message(exc)


def provider_message(exc: BaseException) -> str:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            for key in ("message", "status", "code"):
                value = error.get(key)
                if isinstance(value, str) and value.strip():
                    return _clip(value)
        for key in ("message", "detail"):
            value = body.get(key)
            if isinstance(value, str) and value.strip():
                return _clip(value)
        return _clip(json.dumps(body, ensure_ascii=False))
    if isinstance(body, str) and body.strip():
        return _clip(body)

    response = getattr(exc, "response", None)
    text = getattr(response, "text", None)
    if isinstance(text, str) and text.strip():
        return _clip(text)
    return ""


def _clip(text: str, limit: int = 400) -> str:
    squashed = " ".join(str(text).split())
    return squashed if len(squashed) <= limit else squashed[:limit] + "..."


def _safe_message(exc: BaseException) -> str:
    """Error text with the API key redacted if a provider echoed it back."""
    text = str(exc)
    key = getattr(exc, "api_key", None)
    if key:
        text = text.replace(str(key), "<redacted>")
    return text
