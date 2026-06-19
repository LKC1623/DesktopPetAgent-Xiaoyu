import pytest

from ai.llm_config import LLMConfig, load_llm_config


def test_llm_config_defaults_to_fake_provider(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    assert load_llm_config() == LLMConfig(
        provider="fake",
        model="fake-local",
    )


def test_llm_config_reads_fake_values_from_environment():
    config = LLMConfig.from_environment(
        {"LLM_PROVIDER": "fake", "LLM_MODEL": "test-fake-model"}
    )

    assert config.provider == "fake"
    assert config.model == "test-fake-model"


def test_llm_config_rejects_real_provider_in_v1_4_1():
    with pytest.raises(ValueError, match="Only the fake LLM provider"):
        LLMConfig.from_environment(
            {"LLM_PROVIDER": "openai", "LLM_MODEL": "gpt-example"}
        )
