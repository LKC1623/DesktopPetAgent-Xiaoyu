from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values


DEFAULT_AGENT_PLANNER_TIMEOUT_SECONDS = 20.0
DEFAULT_AGENT_PLANNER_MAX_TOOL_CALLS = 1
MAX_AGENT_PLANNER_TIMEOUT_SECONDS = 60.0


def _value(values: Mapping[str, str | None], key: str, default: str) -> str:
    raw_value = values.get(key, default)
    return raw_value if isinstance(raw_value, str) else default


def _parse_bool(raw_value: str) -> bool:
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_timeout(raw_value: str) -> float:
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return DEFAULT_AGENT_PLANNER_TIMEOUT_SECONDS
    if value <= 0 or value > MAX_AGENT_PLANNER_TIMEOUT_SECONDS:
        return DEFAULT_AGENT_PLANNER_TIMEOUT_SECONDS
    return value


def _parse_max_tool_calls(raw_value: str) -> int:
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return DEFAULT_AGENT_PLANNER_MAX_TOOL_CALLS
    return value if value == 1 else DEFAULT_AGENT_PLANNER_MAX_TOOL_CALLS


@dataclass(frozen=True, slots=True)
class AgentPlannerConfig:
    natural_language_enabled: bool = False
    provider: str = "command"
    model: str = ""
    timeout_seconds: float = DEFAULT_AGENT_PLANNER_TIMEOUT_SECONDS
    max_tool_calls: int = DEFAULT_AGENT_PLANNER_MAX_TOOL_CALLS
    note_read_tools_enabled: bool = False
    note_create_enabled: bool = False
    task_read_tools_enabled: bool = False
    task_create_enabled: bool = False

    @classmethod
    def from_values(
        cls,
        values: Mapping[str, str | None],
    ) -> "AgentPlannerConfig":
        provider = _value(values, "AGENT_PLANNER_PROVIDER", "command").strip().lower()
        if not provider:
            provider = "command"
        return cls(
            natural_language_enabled=_parse_bool(
                _value(values, "AGENT_NATURAL_LANGUAGE_ENABLED", "false")
            ),
            provider=provider,
            model=_value(values, "AGENT_PLANNER_MODEL", "").strip(),
            timeout_seconds=_parse_timeout(
                _value(values, "AGENT_PLANNER_TIMEOUT_SECONDS", "20")
            ),
            max_tool_calls=_parse_max_tool_calls(
                _value(values, "AGENT_PLANNER_MAX_TOOL_CALLS", "1")
            ),
            note_read_tools_enabled=_parse_bool(
                _value(values, "AGENT_PLANNER_NOTE_READ_TOOLS_ENABLED", "false")
            ),
            note_create_enabled=_parse_bool(
                _value(values, "AGENT_PLANNER_NOTE_CREATE_ENABLED", "false")
            ),
            task_read_tools_enabled=_parse_bool(
                _value(values, "AGENT_PLANNER_TASK_READ_TOOLS_ENABLED", "false")
            ),
            task_create_enabled=_parse_bool(
                _value(values, "AGENT_PLANNER_TASK_CREATE_ENABLED", "false")
            ),
        )


def load_agent_planner_config(
    env_path: str | Path | None = None,
    environ: Mapping[str, str | None] | None = None,
) -> AgentPlannerConfig:
    file_values: dict[str, str | None] = {}
    if env_path is not None:
        path = Path(env_path)
        if path.is_file():
            file_values.update(dotenv_values(path))

    system_values = os.environ if environ is None else environ
    return AgentPlannerConfig.from_values({**file_values, **dict(system_values)})
