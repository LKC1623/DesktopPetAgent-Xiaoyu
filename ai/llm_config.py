from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True, slots=True)
class LLMConfig:
    provider: str = "fake"
    model: str = "fake-local"

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "LLMConfig":
        values = os.environ if environ is None else environ
        provider = values.get("LLM_PROVIDER", "fake").strip().lower() or "fake"
        if provider != "fake":
            raise ValueError("Only the fake LLM provider is supported in V1.4.1")
        model = values.get("LLM_MODEL", "fake-local").strip() or "fake-local"
        return cls(provider=provider, model=model)


def load_llm_config() -> LLMConfig:
    return LLMConfig.from_environment()
