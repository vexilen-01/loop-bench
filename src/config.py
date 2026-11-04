"""Provider configuration resolved from environment variables.

Only names are documented here; real keys live in `.env` (never committed) and are
read at runtime through `load_settings`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROVIDER = "gemini"


@dataclass(frozen=True)
class ProviderSpec:
    """How to reach one OpenAI-compatible provider."""

    name: str
    base_url: str
    api_key_env: str
    default_daily_cap: int
    default_daily_token_cap: int
    default_requests_per_minute: int | None = None
    default_tokens_per_minute: int | None = None


PROVIDERS: dict[str, ProviderSpec] = {
    "gemini": ProviderSpec(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key_env="GEMINI_API_KEY",
        # Free tier for small Gemini models is commonly 20 requests/day.
        default_daily_cap=20,
        default_daily_token_cap=200_000,
        # Gemini's free tier is usually limited to 250K tokens/minute.
        default_tokens_per_minute=250_000,
    ),
    "groq": ProviderSpec(
        name="groq",
        base_url="https://api.groq.com/openai/v1",
        api_key_env="GROQ_API_KEY",
        default_daily_cap=200,
        default_daily_token_cap=200_000,
        # Groq's free tier for an 8K-context model is 8,000 tokens/minute.
        default_tokens_per_minute=8_000,
    ),
    "openrouter": ProviderSpec(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="OPENROUTER_API_KEY",
        default_daily_cap=200,
        default_daily_token_cap=200_000,
    ),
}


class ConfigError(RuntimeError):
    """Raised when the environment does not describe a usable provider."""


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    api_key: str
    base_url: str
    daily_request_cap: int
    daily_request_cap_source: str = "provider default"
    daily_token_cap: int | None = None
    daily_token_cap_source: str = "provider default"
    requests_per_minute: int | None = None
    requests_per_minute_source: str = "provider default"
    tokens_per_minute: int | None = None
    tokens_per_minute_source: str = "provider default"

    @property
    def min_interval_s(self) -> float:
        """Seconds to leave between HTTP attempts, derived from the RPM limit."""
        return 60.0 / self.requests_per_minute if self.requests_per_minute else 0.0


def load_env(dotenv_path: Path | None = None) -> None:
    """Load `.env` into the process environment without overriding real env vars.

    Called by entry points only, so importing the package never reads secrets.
    """
    load_dotenv(dotenv_path=dotenv_path or REPO_ROOT / ".env", override=False)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build `Settings` from the environment, failing loudly on anything missing."""
    source = os.environ if env is None else env

    provider_name = (source.get("PROVIDER") or DEFAULT_PROVIDER).strip().lower()
    spec = PROVIDERS.get(provider_name)
    if spec is None:
        supported = ", ".join(sorted(PROVIDERS))
        raise ConfigError(f"Unknown PROVIDER={provider_name!r}. Supported: {supported}.")

    model = (source.get("MODEL") or "").strip()
    if not model:
        raise ConfigError("MODEL is not set. Add MODEL=<model-id> to your .env file.")

    api_key = (source.get(spec.api_key_env) or "").strip()
    if not api_key:
        raise ConfigError(
            f"PROVIDER={provider_name} requires {spec.api_key_env} to be set. "
            "Add it to your .env file; it is never logged."
        )

    cap, cap_source = resolve_daily_cap(spec, source)
    token_cap, token_cap_source = resolve_daily_token_cap(spec, source)
    rpm, rpm_source = resolve_requests_per_minute(spec, source)
    tpm, tpm_source = resolve_tokens_per_minute(spec, source)

    return Settings(
        provider=provider_name,
        model=model,
        api_key=api_key,
        base_url=spec.base_url,
        daily_request_cap=cap,
        daily_request_cap_source=cap_source,
        daily_token_cap=token_cap,
        daily_token_cap_source=token_cap_source,
        requests_per_minute=rpm,
        requests_per_minute_source=rpm_source,
        tokens_per_minute=tpm,
        tokens_per_minute_source=tpm_source,
    )


def resolve_daily_cap(spec: ProviderSpec, env: Mapping[str, str]) -> tuple[int, str]:
    """Per-provider cap: `<PROVIDER>_DAILY_REQUEST_CAP` > `DAILY_REQUEST_CAP` > default."""
    specific = f"{spec.name.upper()}_DAILY_REQUEST_CAP"
    for name in (specific, "DAILY_REQUEST_CAP"):
        raw = env.get(name)
        if raw is not None and raw.strip():
            return _parse_cap(raw, name), name
    return spec.default_daily_cap, f"{spec.name} default"


def resolve_daily_token_cap(spec: ProviderSpec, env: Mapping[str, str]) -> tuple[int | None, str]:
    """Same precedence as requests; `0` disables the daily token budget."""
    specific = f"{spec.name.upper()}_DAILY_TOKEN_CAP"
    for name in (specific, "DAILY_TOKEN_CAP"):
        raw = env.get(name)
        if raw is not None and raw.strip():
            return _parse_cap(raw, name, allow_zero=True) or None, name
    return spec.default_daily_token_cap, f"{spec.name} default"


def resolve_requests_per_minute(spec: ProviderSpec, env: Mapping[str, str]) -> tuple[int | None, str]:
    """Client-side pacing: `<PROVIDER>_REQUESTS_PER_MINUTE` > `REQUESTS_PER_MINUTE` > off."""
    specific = f"{spec.name.upper()}_REQUESTS_PER_MINUTE"
    for name in (specific, "REQUESTS_PER_MINUTE"):
        raw = env.get(name)
        if raw is not None and raw.strip():
            return _parse_cap(raw, name, allow_zero=True) or None, name
    return spec.default_requests_per_minute, f"{spec.name} default"


def resolve_tokens_per_minute(spec: ProviderSpec, env: Mapping[str, str]) -> tuple[int | None, str]:
    """Token pacing: `<PROVIDER>_TOKENS_PER_MINUTE` > `TOKENS_PER_MINUTE` > default."""
    specific = f"{spec.name.upper()}_TOKENS_PER_MINUTE"
    for name in (specific, "TOKENS_PER_MINUTE"):
        raw = env.get(name)
        if raw is not None and raw.strip():
            return _parse_cap(raw, name, allow_zero=True) or None, name
    return spec.default_tokens_per_minute, f"{spec.name} default"


def _parse_cap(raw: str, name: str, *, allow_zero: bool = False) -> int:
    try:
        cap = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}.") from exc
    if cap < 0 or (cap == 0 and not allow_zero):
        raise ConfigError(f"{name} must be {'non-negative' if allow_zero else 'positive'}, got {cap}.")
    return cap
