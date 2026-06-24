from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from app.agent.state import ToolRisk


def _immutable_mapping(values: Mapping[str, object] | None) -> Mapping[str, object]:
    return MappingProxyType(dict(values or {}))


@dataclass(frozen=True)
class AgentRequest:
    prompt: str
    request_id: str = ""
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", _immutable_mapping(self.metadata))


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    tool_name: str
    arguments: Mapping[str, object]
    risk: ToolRisk
    user_confirmation_required: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "arguments", _immutable_mapping(self.arguments))
        if not isinstance(self.risk, ToolRisk):
            object.__setattr__(self, "risk", ToolRisk(self.risk))


@dataclass(frozen=True)
class AgentPlan:
    tool_calls: tuple[ToolCall, ...] | list[ToolCall] = ()
    error_code: str = ""
    safe_summary: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "tool_calls", tuple(self.tool_calls))


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    success: bool
    safe_summary: str
    error_code: str = ""
    duration_ms: int = 0
    data: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "data", _immutable_mapping(self.data))


@dataclass(frozen=True)
class AgentRunResult:
    success: bool
    safe_summary: str
    results: tuple[ToolResult, ...] | list[ToolResult] = ()
    error_code: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "results", tuple(self.results))


@dataclass(frozen=True)
class AgentError:
    error_code: str
    safe_summary: str
