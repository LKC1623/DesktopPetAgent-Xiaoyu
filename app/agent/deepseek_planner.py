from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Mapping, Protocol

import httpx

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.contracts import AgentPlanner, AgentTool
from app.agent.localization import localize_tool_description
from app.agent.models import AgentPlan, AgentRequest, ToolCall
from app.agent.registry import ToolRegistry, normalize_tool_name
from app.agent.state import ToolRisk


DEEPSEEK_BASE_TOOL_NAMES = frozenset(
    {"calculator", "current_time", "list_capabilities"}
)
DEEPSEEK_NOTE_READ_TOOL_NAMES = frozenset({"list_notes", "read_note"})
DEEPSEEK_NOTE_CREATE_TOOL_NAMES = frozenset({"create_note"})


SYSTEM_INSTRUCTION = (
    "You are a planner for a small desktop Agent console. "
    "You understand Chinese and English requests. "
    "Select at most one provided tool. "
    "When creating notes, put only the user's requested note body in content. "
    "Use create_note only for explicit save requests such as 帮我记一下, 记录一下, or 保存为笔记. "
    "不要选择 create_note for questions such as 记得吗 or 你还记得什么. "
    "Use read_note only when the user provides an explicit note_id. "
    "Do not chat freely. If no provided tool matches, return no tool call. "
    "Do not generate multiple tool calls. "
    "Do not execute tools. "
    "Do not answer conversationally."
)


@dataclass(frozen=True, slots=True)
class ProviderToolCall:
    provider_call_id: str
    name: str
    arguments: Mapping[str, object] | str
    risk: str = ""


@dataclass(frozen=True, slots=True)
class DeepSeekPlannerResponse:
    tool_calls: tuple[ProviderToolCall, ...] | list[ProviderToolCall] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tool_calls", tuple(self.tool_calls))


class DeepSeekPlannerClient(Protocol):
    def create_tool_plan(
        self,
        *,
        messages: list[dict[str, str]],
        tools: list[dict[str, object]],
        model: str,
        timeout_seconds: float,
    ) -> DeepSeekPlannerResponse: ...


class DeepSeekPlannerTimeout(Exception):
    pass


class DeepSeekPlannerClientError(Exception):
    pass


class DeepSeekToolPlanningClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._transport = transport

    def create_tool_plan(
        self,
        *,
        messages: list[dict[str, str]],
        tools: list[dict[str, object]],
        model: str,
        timeout_seconds: float,
    ) -> DeepSeekPlannerResponse:
        if not self._api_key.strip():
            raise DeepSeekPlannerClientError("deepseek_missing_api_key")
        if not model.strip():
            raise DeepSeekPlannerClientError("deepseek_missing_model")
        endpoint = f"{self._base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=timeout_seconds, transport=self._transport) as client:
                response = client.post(endpoint, headers=headers, json=payload)
                response.raise_for_status()
        except httpx.TimeoutException as error:
            raise DeepSeekPlannerTimeout("deepseek_timeout") from error
        except (httpx.HTTPStatusError, httpx.RequestError) as error:
            raise DeepSeekPlannerClientError("deepseek_request_failed") from error
        return self._parse_response(response)

    def _parse_response(self, response: httpx.Response) -> DeepSeekPlannerResponse:
        try:
            data = response.json()
            choices = data.get("choices", [])
            message = choices[0].get("message", {})
            raw_tool_calls = message.get("tool_calls") or []
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as error:
            raise DeepSeekPlannerClientError("deepseek_invalid_response") from error
        tool_calls: list[ProviderToolCall] = []
        for raw_call in raw_tool_calls:
            function = raw_call.get("function", {}) if isinstance(raw_call, dict) else {}
            tool_calls.append(
                ProviderToolCall(
                    provider_call_id=str(raw_call.get("id", "")) if isinstance(raw_call, dict) else "",
                    name=str(function.get("name", "")),
                    arguments=function.get("arguments", "{}"),
                )
            )
        return DeepSeekPlannerResponse(tool_calls=tool_calls)


class DeepSeekAgentPlanner(AgentPlanner):
    def __init__(
        self,
        *,
        client: DeepSeekPlannerClient,
        registry: ToolRegistry,
        model: str,
        timeout_seconds: float,
        max_tool_calls: int = 1,
        tool_exposure_config: AgentPlannerConfig | None = None,
    ) -> None:
        self._client = client
        self._registry = registry
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_tool_calls = max_tool_calls
        self._tool_exposure_config = tool_exposure_config or AgentPlannerConfig()

    def plan(self, request: AgentRequest) -> AgentPlan:
        prompt = request.prompt.strip() if isinstance(request.prompt, str) else ""
        try:
            response = self._client.create_tool_plan(
                messages=self._messages_for(prompt),
                tools=planner_tool_schemas(self._registry, self._tool_exposure_config),
                model=self._model,
                timeout_seconds=self._timeout_seconds,
            )
        except DeepSeekPlannerTimeout:
            return self._error("agent_planner_timeout", "Agent planner timed out safely.")
        except DeepSeekPlannerClientError as error:
            if str(error) == "deepseek_missing_api_key":
                return self._error(
                    "deepseek_missing_api_key",
                    "DeepSeek planner API key is not configured.",
                )
            return self._error(
                "agent_planner_provider_error",
                "Agent planner provider failed safely.",
            )
        except Exception:
            return self._error("agent_planner_failed", "Agent planner failed safely.")

        if len(response.tool_calls) == 0:
            return self._error(
                "agent_no_supported_tool",
                "No supported Agent tool matched that request.",
            )
        if len(response.tool_calls) > self._max_tool_calls:
            return self._error(
                "agent_plan_too_many_calls",
                "Agent planner returned too many tool calls.",
            )

        provider_call = response.tool_calls[0]
        arguments = self._parse_arguments(provider_call.arguments)
        if arguments is None:
            return self._error(
                "agent_plan_invalid_arguments",
                "Agent planner returned invalid tool arguments.",
            )
        tool_name = normalize_tool_name(provider_call.name) or provider_call.name
        tool = self._registry.get(tool_name)
        risk = tool.risk if tool is not None else ToolRisk.READ_ONLY
        if tool is not None and not is_tool_allowed_for_planner(
            tool_name,
            tool,
            self._tool_exposure_config,
        ):
            return self._error(
                "agent_no_supported_tool",
                "No supported Agent tool matched that request.",
            )
        return AgentPlan(
            tool_calls=[
                ToolCall(
                    call_id="deepseek-1",
                    tool_name=tool_name,
                    arguments=arguments,
                    risk=risk,
                    user_confirmation_required=risk is not ToolRisk.READ_ONLY,
                )
            ]
        )

    def _messages_for(self, prompt: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": prompt},
        ]

    def _parse_arguments(
        self,
        raw_arguments: Mapping[str, object] | str,
    ) -> Mapping[str, object] | None:
        if isinstance(raw_arguments, Mapping):
            return dict(raw_arguments)
        if isinstance(raw_arguments, str):
            try:
                parsed = json.loads(raw_arguments or "{}")
            except ValueError:
                return None
            return parsed if isinstance(parsed, dict) else None
        return None

    def _error(self, error_code: str, summary: str) -> AgentPlan:
        return AgentPlan(error_code=error_code, safe_summary=summary)


def read_only_tool_schemas(registry: ToolRegistry) -> list[dict[str, object]]:
    return planner_tool_schemas(registry, AgentPlannerConfig())


def planner_tool_schemas(
    registry: ToolRegistry,
    config: AgentPlannerConfig,
) -> list[dict[str, object]]:
    schemas = []
    for name, tool in registry.iter_tools():
        if not is_tool_allowed_for_planner(name, tool, config):
            continue
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": localize_tool_description(name, tool.description),
                    "parameters": _parameters_schema(tool),
                },
            }
        )
    return schemas


def is_tool_allowed_for_planner(
    name: str,
    tool: AgentTool,
    config: AgentPlannerConfig,
) -> bool:
    if name in DEEPSEEK_BASE_TOOL_NAMES:
        return tool.risk is ToolRisk.READ_ONLY
    if config.note_read_tools_enabled and name in DEEPSEEK_NOTE_READ_TOOL_NAMES:
        return tool.risk is ToolRisk.READ_ONLY
    if config.note_create_enabled and name in DEEPSEEK_NOTE_CREATE_TOOL_NAMES:
        return tool.risk is ToolRisk.LOCAL_SIDE_EFFECT
    return False


def _parameters_schema(tool: AgentTool) -> dict[str, object]:
    optional_schema = getattr(tool, "optional_argument_schema", {})
    properties = {
        name: _json_schema_for_type(expected_type)
        for name, expected_type in {
            **dict(tool.argument_schema),
            **dict(optional_schema),
        }.items()
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(tool.argument_schema),
        "additionalProperties": False,
    }


def _json_schema_for_type(expected_type: object) -> dict[str, str]:
    if expected_type is str:
        return {"type": "string"}
    if expected_type is int:
        return {"type": "integer"}
    if expected_type is float:
        return {"type": "number"}
    if expected_type is bool:
        return {"type": "boolean"}
    return {"type": "string"}
