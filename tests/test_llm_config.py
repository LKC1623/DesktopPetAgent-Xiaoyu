import logging

import pytest

from ai.llm_config import LLMConfig, load_llm_config


def test_llm_config_defaults_to_fake_provider(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    assert load_llm_config() == LLMConfig()


def test_llm_config_reads_fake_values_from_environment():
    config = LLMConfig.from_environment(
        {"LLM_PROVIDER": "fake", "LLM_MODEL": "test-fake-model"}
    )

    assert config.provider == "fake"
    assert config.raw_provider == "fake"
    assert config.model == "test-fake-model"


def test_llm_config_reads_deepseek_values_from_environment():
    config = LLMConfig.from_environment(
        {
            "LLM_PROVIDER": "deepseek",
            "LLM_MODEL": "fake-test",
            "DEEPSEEK_API_KEY": "test-key",
            "DEEPSEEK_BASE_URL": "https://example.invalid/v1",
            "DEEPSEEK_MODEL": "deepseek-test",
            "LLM_TIMEOUT_SECONDS": "12.5",
        }
    )

    assert config.provider == "deepseek"
    assert config.raw_provider == "deepseek"
    assert config.model == "fake-test"
    assert config.deepseek_api_key == "test-key"
    assert config.deepseek_base_url == "https://example.invalid/v1"
    assert config.deepseek_model == "deepseek-test"
    assert config.timeout_seconds == 12.5


def test_load_llm_config_reads_explicit_dotenv_path(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "LLM_PROVIDER=deepseek",
                "DEEPSEEK_API_KEY=file-test-key",
                "DEEPSEEK_MODEL=file-model",
            ]
        ),
        encoding="utf-8",
    )

    config = load_llm_config(env_path=env_path, environ={})

    assert config.provider == "deepseek"
    assert config.deepseek_api_key == "file-test-key"
    assert config.deepseek_model == "file-model"


def test_system_environment_including_blanks_overrides_dotenv(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "LLM_PROVIDER=deepseek",
                "LLM_MODEL=file-fake-model",
                "DEEPSEEK_API_KEY=file-test-key",
                "DEEPSEEK_MODEL=file-deepseek-model",
            ]
        ),
        encoding="utf-8",
    )

    config = load_llm_config(
        env_path=env_path,
        environ={
            "LLM_PROVIDER": "fake",
            "LLM_MODEL": "system-fake-model",
            "DEEPSEEK_API_KEY": "",
            "DEEPSEEK_MODEL": "",
        },
    )

    assert config.provider == "fake"
    assert config.model == "system-fake-model"
    assert config.deepseek_api_key == ""
    assert config.deepseek_model == ""


def test_unknown_provider_preserves_raw_value_and_safely_falls_back(
    caplog,
):
    with caplog.at_level(logging.WARNING, logger="ai.llm_config"):
        config = LLMConfig.from_environment(
            {
                "LLM_PROVIDER": "  MysteryProvider  ",
                "DEEPSEEK_API_KEY": "secret-must-not-appear",
            }
        )

    assert config.raw_provider == "  MysteryProvider  "
    assert config.provider == "fake"
    assert caplog.messages == [
        "Unknown LLM_PROVIDER, falling back to fake client."
    ]
    assert "MysteryProvider" not in caplog.text
    assert "secret-must-not-appear" not in caplog.text


def test_explicit_blank_provider_is_preserved_and_uses_fake():
    config = LLMConfig.from_environment({"LLM_PROVIDER": ""})

    assert config.raw_provider == ""
    assert config.provider == "fake"


@pytest.mark.parametrize("raw_timeout", ["", "invalid", "0", "-2"])
def test_invalid_timeout_uses_safe_default(raw_timeout):
    config = LLMConfig.from_environment(
        {"LLM_TIMEOUT_SECONDS": raw_timeout}
    )

    assert config.timeout_seconds == 30.0
