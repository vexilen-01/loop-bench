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
    assert settings.daily_request_cap == 20
    assert settings.daily_request_cap_source == "gemini default"


def test_provider_defaults_to_gemini() -> None:
    env = base_env()
    del env["PROVIDER"]

    assert load_settings(env).provider == "gemini"


@pytest.mark.parametrize(
    ("provider", "key_env", "base_url", "cap"),
    [
        ("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1", 200),
        ("openrouter", "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", 200),
        ("gemini", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/", 20),
    ],
)
def test_each_provider_has_its_own_endpoint_and_default_cap(
    provider: str, key_env: str, base_url: str, cap: int
) -> None:
    settings = load_settings(
        {"PROVIDER": provider, "MODEL": "some-model", key_env: "key-for-tests"}
    )

    assert settings.base_url == base_url
    assert settings.daily_request_cap == cap


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ConfigError, match="Unknown PROVIDER"):
        load_settings(base_env(PROVIDER="anthropic"))


def test_missing_model_is_rejected() -> None:
    with pytest.raises(ConfigError, match="MODEL"):
        load_settings(base_env(MODEL=""))


def test_missing_key_for_selected_provider_is_rejected() -> None:
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        load_settings(base_env(GEMINI_API_KEY=""))

    with pytest.raises(ConfigError, match="GROQ_API_KEY"):
        load_settings({"PROVIDER": "groq", "MODEL": "m", "GEMINI_API_KEY": "not-used"})


def test_other_provider_keys_are_not_required() -> None:
    settings = load_settings(base_env(GROQ_API_KEY="", OPENROUTER_API_KEY=""))

    assert settings.provider == "gemini"


def test_global_cap_overrides_the_provider_default() -> None:
    settings = load_settings(base_env(DAILY_REQUEST_CAP="7"))

    assert settings.daily_request_cap == 7
    assert settings.daily_request_cap_source == "DAILY_REQUEST_CAP"


def test_provider_specific_cap_beats_the_global_cap() -> None:
    settings = load_settings(
        base_env(PROVIDER="groq", GROQ_API_KEY="key", DAILY_REQUEST_CAP="7", GROQ_DAILY_REQUEST_CAP="5")
    )

    assert settings.daily_request_cap == 5
    assert settings.daily_request_cap_source == "GROQ_DAILY_REQUEST_CAP"


def test_provider_specific_cap_does_not_leak_to_other_providers() -> None:
    settings = load_settings(base_env(GEMINI_DAILY_REQUEST_CAP="3", PROVIDER="groq", GROQ_API_KEY="k"))

    assert settings.daily_request_cap == 200


def test_empty_cap_variables_fall_back_to_the_default() -> None:
    settings = load_settings(base_env(GEMINI_DAILY_REQUEST_CAP="", DAILY_REQUEST_CAP=""))

    assert settings.daily_request_cap == 20


def test_invalid_request_cap_is_rejected() -> None:
    with pytest.raises(ConfigError, match="DAILY_REQUEST_CAP"):
        load_settings(base_env(DAILY_REQUEST_CAP="lots"))

    with pytest.raises(ConfigError, match="DAILY_REQUEST_CAP"):
        load_settings(base_env(DAILY_REQUEST_CAP="0"))

    with pytest.raises(ConfigError, match="GEMINI_DAILY_REQUEST_CAP"):
        load_settings(base_env(GEMINI_DAILY_REQUEST_CAP="-1"))
