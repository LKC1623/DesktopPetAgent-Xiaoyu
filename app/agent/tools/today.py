from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timezone

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.notes.models import AgentNoteSummary
from app.agent.notes.store import AgentNoteStore
from app.agent.reminders.models import AgentReminderSummary, ReminderStatus
from app.agent.reminders.store import AgentReminderStore
from app.agent.state import ToolRisk
from app.agent.tasks.models import AgentTaskPriority, AgentTaskSummary
from app.agent.tasks.store import AgentTaskStore


class TodayOverviewTool(AgentTool):
    name = "today_overview"
    description = "Show a safe read-only overview for today."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema: Mapping[str, type] = {}

    def __init__(
        self,
        *,
        task_store: AgentTaskStore,
        reminder_store: AgentReminderStore,
        note_store: AgentNoteStore,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._task_store = task_store
        self._reminder_store = reminder_store
        self._note_store = note_store
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            now = _to_aware(self._clock())
            tasks = self._task_store.list_summaries()
            reminders = self._reminder_store.list_summaries()
            notes = self._note_store.list_summaries()
        except Exception:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Today overview is unavailable.",
                error_code="agent_today_unavailable",
            )

        today_reminders, overdue_reminders = _split_reminders(reminders, now)
        data = {
            "operation": "today_overview",
            "tasks": [_safe_task(summary) for summary in _sort_tasks(tasks)],
            "today_reminders": [
                _safe_reminder(summary) for summary in today_reminders
            ],
            "overdue_reminders": [
                _safe_reminder(summary) for summary in overdue_reminders
            ],
            "recent_notes": [_safe_note(summary) for summary in notes[:3]],
            "today": now.date().isoformat(),
        }
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="Today overview ready.",
            data=data,
        )


def _sort_tasks(tasks: list[AgentTaskSummary]) -> list[AgentTaskSummary]:
    priority_order = {
        AgentTaskPriority.HIGH: 0,
        AgentTaskPriority.NORMAL: 1,
        AgentTaskPriority.LOW: 2,
    }
    return sorted(
        tasks,
        key=lambda task: (
            priority_order.get(task.priority, 1),
            -task.created_at_utc.timestamp(),
        ),
    )


def _split_reminders(
    reminders: list[AgentReminderSummary],
    now: datetime,
) -> tuple[list[AgentReminderSummary], list[AgentReminderSummary]]:
    today: list[AgentReminderSummary] = []
    overdue: list[AgentReminderSummary] = []
    for reminder in reminders:
        if reminder.status is not ReminderStatus.SCHEDULED:
            continue
        due_at = _to_aware(reminder.due_at_utc)
        if due_at < now:
            overdue.append(reminder)
        elif due_at.date() == now.date():
            today.append(reminder)
    return (
        sorted(today, key=lambda item: _to_aware(item.due_at_utc)),
        sorted(overdue, key=lambda item: _to_aware(item.due_at_utc)),
    )


def _safe_task(summary: AgentTaskSummary) -> dict[str, str]:
    return {
        "title": summary.title,
        "priority": summary.priority.value,
        "created_at_utc": _to_aware(summary.created_at_utc).isoformat(),
    }


def _safe_reminder(summary: AgentReminderSummary) -> dict[str, str]:
    return {
        "message": summary.safe_summary,
        "due_at_utc": _to_aware(summary.due_at_utc).isoformat(),
    }


def _safe_note(summary: AgentNoteSummary) -> dict[str, str]:
    return {
        "title": summary.title,
        "created_at": summary.created_at.isoformat(),
    }


def _to_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
