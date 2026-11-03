from __future__ import annotations

import pytest

from src.config import ConfigError, load_settings


def base_env(**overrides: str) -> dict[str, str]:
    env = {
        "PROVIDER": "gemini",
        "MODEL": "gemini-test",
        "GEMINI_API_KEY": "key-for-tests",
    }
    env.update(overrides)
    return env


def test_settings_from_environment() -> None:
    settings = load_settings(base_env())

    assert settings.provider == "gemini"
    assert settings.model == "gemini-test"
    assert settings.api_key == "key-for-tests"
    assert settings.base_url.startswith("https://generativelanguage.googleapis.com/")
    assert settings.daily_request_cap == 200


def test_provider_defaults_to_gemini() -> None:
    env = base_env()
    del env["PROVIDER"]

    assert load_settings(env).provider == "gemini"


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ConfigError, match="Unknown PROVIDER"):
        load_settings(base_env(PROVIDER="anthropic"))


def test_missing_model_is_rejected() -> None:
    with pytest.raises(ConfigError, match="MODEL"):
        load_settings(base_env(MODEL=""))


def test_missing_key_for_selected_provider_is_rejected() -> None:
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        load_settings(base_env(GEMINI_API_KEY=""))


def test_other_provider_keys_are_not_required() -> None:
    settings = load_settings(base_env(GROQ_API_KEY="", OPENROUTER_API_KEY=""))

    assert settings.provider == "gemini"


def test_request_cap_is_configurable() -> None:
    assert load_settings(base_env(DAILY_REQUEST_CAP="7")).daily_request_cap == 7


def test_invalid_request_cap_is_rejected() -> None:
    with pytest.raises(ConfigError, match="DAILY_REQUEST_CAP"):
        load_settings(base_env(DAILY_REQUEST_CAP="lots"))

    with pytest.raises(ConfigError, match="DAILY_REQUEST_CAP"):
        load_settings(base_env(DAILY_REQUEST_CAP="0"))
