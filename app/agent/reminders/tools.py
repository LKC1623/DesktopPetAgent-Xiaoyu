from __future__ import annotations

from datetime import timedelta

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.reminders.store import AgentReminderStore, AgentReminderStoreError
from app.agent.state import ToolRisk


class CreateReminderTool(AgentTool):
    name = "create_reminder"
    description = "Create a local Agent reminder."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    timeout_seconds = 2.0
    argument_schema = {"message": str, "delay_seconds": int, "duration_text": str}

    def __init__(self, store: AgentReminderStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        message = str(call.arguments.get("message") or "")
        delay_seconds = int(call.arguments.get("delay_seconds") or 0)
        duration_text = str(call.arguments.get("duration_text") or "")
        try:
            now = self._store._clock()  # type: ignore[attr-defined]
            reminder = self._store.create(
                message=message,
                due_at_utc=now + timedelta(seconds=delay_seconds),
            )
        except AgentReminderStoreError as error:
            return _reminder_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"提醒已创建：将在 {_format_duration(delay_seconds, duration_text)}后提醒你。",
            data={
                "operation": "create_reminder",
                "duration_text": duration_text,
                "delay_seconds": delay_seconds,
                "reminder": reminder.to_safe_dict(),
            },
        )


class ListRemindersTool(AgentTool):
    name = "list_reminders"
    description = "List local Agent reminders."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def __init__(self, store: AgentReminderStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            reminders = [
                summary.to_safe_dict()
                for summary in self._store.list_summaries()
                if summary.status.value == "scheduled"
            ]
        except AgentReminderStoreError as error:
            return _reminder_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"Listed {len(reminders)} reminders.",
            data={"operation": "list_reminders", "reminders": reminders},
        )


class CancelReminderTool(AgentTool):
    name = "cancel_reminder"
    description = "Cancel a scheduled local Agent reminder."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    timeout_seconds = 1.0
    argument_schema = {"reminder_id": str}

    def __init__(self, store: AgentReminderStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        reminder_id = str(call.arguments.get("reminder_id") or "")
        try:
            reminder = self._store.cancel(reminder_id)
        except AgentReminderStoreError as error:
            return _reminder_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="提醒已取消。",
            data={"operation": "cancel_reminder", "reminder": reminder.to_safe_dict()},
        )


class ReminderHelpTool(AgentTool):
    name = "reminder_help"
    description = "Show local reminder command help."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def execute(self, call: ToolCall) -> ToolResult:
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="提醒命令：/remind 10m 休息一下",
            data={"operation": "reminder_help"},
        )


def _reminder_error(call_id: str, error_code: str) -> ToolResult:
    return ToolResult(
        call_id=call_id,
        success=False,
        safe_summary="Reminder tool failed safely.",
        error_code=error_code,
    )


def _format_duration(delay_seconds: int, duration_text: str) -> str:
    if duration_text.endswith("s"):
        return f"{delay_seconds} 秒"
    if duration_text.endswith("m"):
        return f"{delay_seconds // 60} 分钟"
    if duration_text.endswith("h"):
        return f"{delay_seconds // 3600} 小时"
    if duration_text.endswith("d"):
        return f"{delay_seconds // 86400} 天"
    return f"{delay_seconds} 秒"
