from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values


LOGGER = logging.getLogger(__name__)
UNKNOWN_PROVIDER_WARNING = "Unknown LLM_PROVIDER, falling back to fake client."
DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-v4-flash"
DEFAULT_TIMEOUT_SECONDS = 30.0
PROJECT_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def _value(
    values: Mapping[str, str | None],
    key: str,
    default: str,
) -> str:
    raw_value = values.get(key, default)
    return raw_value if isinstance(raw_value, str) else ""


def _parse_timeout(raw_timeout: str) -> float:
    try:
        timeout = float(raw_timeout)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS
    return timeout if timeout > 0 else DEFAULT_TIMEOUT_SECONDS


@dataclass(frozen=True, slots=True)
class LLMConfig:
    provider: str = "fake"
    raw_provider: str = "fake"
    model: str = "fake-local"
    deepseek_api_key: str = ""
    deepseek_base_url: str = DEFAULT_DEEPSEEK_BASE_URL
    deepseek_model: str = DEFAULT_DEEPSEEK_MODEL
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str | None] | None = None,
    ) -> "LLMConfig":
        values = os.environ if environ is None else environ
        raw_provider = _value(values, "LLM_PROVIDER", "fake")
        requested_provider = raw_provider.strip().lower()
        if requested_provider in {"", "fake"}:
            provider = "fake"
        elif requested_provider == "deepseek":
            provider = "deepseek"
        else:
            provider = "fake"
            LOGGER.warning(UNKNOWN_PROVIDER_WARNING)

        return cls(
            provider=provider,
            raw_provider=raw_provider,
            model=_value(values, "LLM_MODEL", "fake-local"),
            deepseek_api_key=_value(values, "DEEPSEEK_API_KEY", ""),
            deepseek_base_url=_value(
                values,
                "DEEPSEEK_BASE_URL",
                DEFAULT_DEEPSEEK_BASE_URL,
            ),
            deepseek_model=_value(
                values,
                "DEEPSEEK_MODEL",
                DEFAULT_DEEPSEEK_MODEL,
            ),
            timeout_seconds=_parse_timeout(
                _value(values, "LLM_TIMEOUT_SECONDS", "30")
            ),
        )


def load_llm_config(
    env_path: str | Path | None = None,
    environ: Mapping[str, str | None] | None = None,
) -> LLMConfig:
    path = Path(env_path) if env_path is not None else PROJECT_ENV_PATH
    file_values: dict[str, str | None] = {}
    if path.is_file():
        file_values.update(dotenv_values(path))

    system_values = os.environ if environ is None else environ
    merged_values = {**file_values, **dict(system_values)}
    return LLMConfig.from_environment(merged_values)
