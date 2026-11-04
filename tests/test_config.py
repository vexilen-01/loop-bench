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


def test_token_cap_defaults_to_the_provider_value() -> None:
    settings = load_settings(base_env())

    assert settings.daily_token_cap == 200_000
    assert settings.daily_token_cap_source == "gemini default"


def test_global_token_cap_overrides_the_provider_default() -> None:
    settings = load_settings(base_env(DAILY_TOKEN_CAP="12345"))

    assert settings.daily_token_cap == 12_345
    assert settings.daily_token_cap_source == "DAILY_TOKEN_CAP"


def test_provider_specific_token_cap_beats_the_global_cap() -> None:
    settings = load_settings(
        base_env(
            PROVIDER="groq",
            GROQ_API_KEY="key",
            DAILY_TOKEN_CAP="12345",
            GROQ_DAILY_TOKEN_CAP="555",
        )
    )

    assert settings.daily_token_cap == 555
    assert settings.daily_token_cap_source == "GROQ_DAILY_TOKEN_CAP"


def test_zero_token_cap_disables_the_daily_budget() -> None:
    settings = load_settings(base_env(GEMINI_DAILY_TOKEN_CAP="0"))

    assert settings.daily_token_cap is None


def test_token_and_request_caps_are_independent() -> None:
    settings = load_settings(
        base_env(GROQ_DAILY_REQUEST_CAP="9", GROQ_DAILY_TOKEN_CAP="", PROVIDER="groq", GROQ_API_KEY="k")
    )

    assert settings.daily_request_cap == 9
    assert settings.daily_token_cap == 200_000


def test_invalid_token_cap_is_rejected() -> None:
    with pytest.raises(ConfigError, match="DAILY_TOKEN_CAP"):
        load_settings(base_env(DAILY_TOKEN_CAP="plenty"))

    with pytest.raises(ConfigError, match="DAILY_TOKEN_CAP"):
        load_settings(base_env(DAILY_TOKEN_CAP="-5"))


def test_pacing_is_off_by_default() -> None:
    settings = load_settings(base_env())

    assert settings.requests_per_minute is None
    assert settings.min_interval_s == 0.0


def test_global_rpm_sets_the_pacing_interval() -> None:
    settings = load_settings(base_env(REQUESTS_PER_MINUTE="60"))

    assert settings.requests_per_minute == 60
    assert settings.requests_per_minute_source == "REQUESTS_PER_MINUTE"
    assert settings.min_interval_s == 1.0


def test_provider_specific_rpm_beats_the_global_one() -> None:
    settings = load_settings(
        base_env(
            PROVIDER="groq",
            GROQ_API_KEY="key",
            REQUESTS_PER_MINUTE="60",
            GROQ_REQUESTS_PER_MINUTE="30",
        )
    )

    assert settings.requests_per_minute == 30
    assert settings.requests_per_minute_source == "GROQ_REQUESTS_PER_MINUTE"


def test_zero_rpm_disables_pacing() -> None:
    settings = load_settings(base_env(GEMINI_REQUESTS_PER_MINUTE="0"))

    assert settings.requests_per_minute is None


def test_invalid_rpm_is_rejected() -> None:
    with pytest.raises(ConfigError, match="REQUESTS_PER_MINUTE"):
        load_settings(base_env(REQUESTS_PER_MINUTE="fast"))

    with pytest.raises(ConfigError, match="REQUESTS_PER_MINUTE"):
        load_settings(base_env(REQUESTS_PER_MINUTE="-1"))


def test_token_pacing_defaults_follow_the_provider() -> None:
    gemini = load_settings(base_env())
    groq = load_settings(base_env(PROVIDER="groq", GROQ_API_KEY="key"))
    openrouter = load_settings(
        base_env(PROVIDER="openrouter", OPENROUTER_API_KEY="key")
    )

    assert gemini.tokens_per_minute == 250_000
    assert groq.tokens_per_minute == 8_000
    assert openrouter.tokens_per_minute is None


def test_provider_tpm_beats_the_global_value() -> None:
    settings = load_settings(
        base_env(
            PROVIDER="groq",
            GROQ_API_KEY="key",
            TOKENS_PER_MINUTE="12000",
            GROQ_TOKENS_PER_MINUTE="6000",
        )
    )

    assert settings.tokens_per_minute == 6_000
    assert settings.tokens_per_minute_source == "GROQ_TOKENS_PER_MINUTE"


def test_zero_tpm_disables_token_pacing() -> None:
    settings = load_settings(base_env(GEMINI_TOKENS_PER_MINUTE="0"))

    assert settings.tokens_per_minute is None


def test_invalid_tpm_is_rejected() -> None:
    with pytest.raises(ConfigError, match="TOKENS_PER_MINUTE"):
        load_settings(base_env(TOKENS_PER_MINUTE="lots"))
