from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.state import ToolRisk


class CurrentTimeTool(AgentTool):
    name = "current_time"
    description = "Return the current local date and time."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or datetime.now

    def execute(self, call: ToolCall) -> ToolResult:
        current = self._clock()
        date_text = current.strftime("%Y-%m-%d")
        time_text = current.strftime("%H:%M:%S")
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"Current local time: {date_text} {time_text}",
            data={
                "iso": current.isoformat(),
                "date": date_text,
                "time": time_text,
            },
        )
