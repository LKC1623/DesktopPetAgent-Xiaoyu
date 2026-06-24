from __future__ import annotations

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.registry import ToolRegistry
from app.agent.state import ToolRisk


class ListCapabilitiesTool(AgentTool):
    name = "list_capabilities"
    description = "List available read-only Agent tool capabilities."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    def execute(self, call: ToolCall) -> ToolResult:
        capabilities = self._registry.list_capabilities()
        names = ", ".join(item["name"] for item in capabilities)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"Available tools: {names}" if names else "No tools available.",
            data={"capabilities": capabilities},
        )
