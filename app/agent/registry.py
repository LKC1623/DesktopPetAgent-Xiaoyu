from __future__ import annotations

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.state import ToolRisk


def normalize_tool_name(name: str) -> str:
    normalized = name.strip().lower()
    if not normalized:
        return ""
    if any(part in normalized for part in ("/", "\\", "..")):
        return ""
    return normalized


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> ToolResult:
        name = normalize_tool_name(tool.name)
        if not name:
            return ToolResult(
                call_id="register",
                success=False,
                safe_summary="Tool name is invalid.",
                error_code="agent_tool_invalid_name",
            )
        if tool.risk is ToolRisk.DESTRUCTIVE:
            return ToolResult(
                call_id="register",
                success=False,
                safe_summary="Destructive tools are not allowed.",
                error_code="agent_destructive_tool_rejected",
            )
        if name in self._tools:
            return ToolResult(
                call_id="register",
                success=False,
                safe_summary="Tool name is already registered.",
                error_code="agent_tool_duplicate",
            )
        self._tools[name] = tool
        return ToolResult(
            call_id="register",
            success=True,
            safe_summary="Tool registered.",
        )

    def get(self, name: str) -> AgentTool | None:
        normalized = normalize_tool_name(name)
        if not normalized:
            return None
        return self._tools.get(normalized)

    def iter_tools(self) -> list[tuple[str, AgentTool]]:
        return sorted(self._tools.items())

    def list_capabilities(self) -> list[dict[str, str]]:
        return [
            {
                "name": name,
                "description": tool.description,
                "risk": tool.risk.value,
            }
            for name, tool in sorted(self._tools.items())
        ]

    def execute(self, call: ToolCall, *, confirmed: bool = False) -> ToolResult:
        tool = self.get(call.tool_name)
        if tool is None:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary=f"Tool not found: {call.tool_name}",
                error_code="agent_tool_not_found",
            )
        if call.risk is not tool.risk:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Tool risk did not match registry metadata.",
                error_code="agent_tool_risk_mismatch",
            )
        if tool.risk is not ToolRisk.READ_ONLY and not confirmed:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Tool call requires confirmation.",
                error_code="agent_tool_confirmation_required",
            )
        error_code = tool.validate_arguments(call.arguments)
        if error_code:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Tool arguments are invalid.",
                error_code=error_code,
            )
        try:
            return tool.execute(call)
        except Exception:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Tool failed safely.",
                error_code="agent_tool_failed",
            )
