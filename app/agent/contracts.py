from __future__ import annotations

from collections.abc import Mapping

from app.agent.models import AgentPlan, AgentRequest, ToolCall, ToolResult
from app.agent.state import ToolRisk


class AgentPlanner:
    def plan(self, request: AgentRequest) -> AgentPlan:
        raise NotImplementedError


class AgentTool:
    name: str = ""
    description: str = ""
    risk: ToolRisk = ToolRisk.READ_ONLY
    timeout_seconds: float = 3.0
    argument_schema: Mapping[str, type | tuple[type, ...]] = {}

    def validate_arguments(self, arguments: Mapping[str, object]) -> str:
        expected_names = set(self.argument_schema)
        actual_names = set(arguments)
        if actual_names != expected_names:
            return "agent_tool_invalid_arguments"
        for name, expected_type in self.argument_schema.items():
            if not isinstance(arguments.get(name), expected_type):
                return "agent_tool_invalid_arguments"
        return ""

    def execute(self, call: ToolCall) -> ToolResult:
        raise NotImplementedError
