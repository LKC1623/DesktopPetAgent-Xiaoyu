from __future__ import annotations

from app.agent.contracts import AgentPlanner
from app.agent.models import AgentPlan, AgentRequest, ToolCall
from app.agent.state import ToolRisk


class CommandAgentPlanner(AgentPlanner):
    def __init__(self, *, max_command_length: int = 240) -> None:
        self.max_command_length = max_command_length

    def plan(self, request: AgentRequest) -> AgentPlan:
        command = request.prompt.strip() if isinstance(request.prompt, str) else ""
        if not command:
            return self._error(
                "agent_command_empty",
                "Agent command is empty.",
            )
        if len(command) > self.max_command_length:
            return self._error(
                "agent_command_too_long",
                "Agent command is too long.",
            )
        if not command.startswith("/"):
            return self._error(
                "agent_command_unknown",
                "Agent commands must start with '/'.",
            )

        head, _, tail = command.partition(" ")
        normalized = head.lower()
        if normalized == "/calc":
            expression = tail.strip()
            if not expression:
                return self._error(
                    "agent_command_empty",
                    "Calculator command needs an expression.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="calculator",
                        arguments={"expression": expression},
                        risk=ToolRisk.READ_ONLY,
                        user_confirmation_required=False,
                    )
                ]
            )
        if normalized == "/time":
            return self._single_read_only_call("current_time")
        if normalized in {"/tools", "/help"}:
            return self._single_read_only_call("list_capabilities")
        return self._error(
            "agent_command_unknown",
            f"Unknown Agent command: {head}",
        )

    def _single_read_only_call(self, tool_name: str) -> AgentPlan:
        return AgentPlan(
            tool_calls=[
                ToolCall(
                    call_id="command-1",
                    tool_name=tool_name,
                    arguments={},
                    risk=ToolRisk.READ_ONLY,
                    user_confirmation_required=False,
                )
            ]
        )

    def _error(self, error_code: str, summary: str) -> AgentPlan:
        return AgentPlan(error_code=error_code, safe_summary=summary)
