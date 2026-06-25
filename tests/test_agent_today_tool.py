from __future__ import annotations

from datetime import datetime, timezone

from app.agent.localization import format_tool_result
from app.agent.models import ToolCall
from app.agent.notes.models import AgentNote, AgentNoteSummary
from app.agent.notes.store import AgentNoteStore
from app.agent.reminders.models import AgentReminder, AgentReminderSummary, ReminderStatus
from app.agent.reminders.store import AgentReminderStore
from app.agent.state import ToolRisk
from app.agent.tasks.models import AgentTask, AgentTaskPriority, AgentTaskSummary, TaskStatus
from app.agent.tasks.store import AgentTaskStore
from app.agent.tools.today import TodayOverviewTool


NOW = datetime(2026, 6, 25, 15, 0, tzinfo=timezone.utc)


class FakeTaskStore(AgentTaskStore):
    def __init__(self, summaries: list[AgentTaskSummary]) -> None:
        self.summaries = summaries
        self.write_calls = 0

    def create(self, *, title: str, notes: str = "", priority: str = "normal", due_hint: str = "") -> AgentTask:
        self.write_calls += 1
        raise AssertionError("today overview must not create tasks")

    def list_summaries(self, *, include_completed: bool = False) -> list[AgentTaskSummary]:
        return list(self.summaries)

    def read(self, task_id: str) -> AgentTask:
        raise AssertionError("today overview must not read task details")

    def complete(self, task_id: str) -> AgentTask:
        self.write_calls += 1
        raise AssertionError("today overview must not complete tasks")


class FakeReminderStore(AgentReminderStore):
    def __init__(self, summaries: list[AgentReminderSummary]) -> None:
        self.summaries = summaries
        self.write_calls = 0

    def create(self, *, message: str, due_at_utc: datetime) -> AgentReminder:
        self.write_calls += 1
        raise AssertionError("today overview must not create reminders")

    def list_summaries(self) -> list[AgentReminderSummary]:
        return list(self.summaries)

    def list_scheduled(self) -> list[AgentReminder]:
        raise AssertionError("today overview should use summary-only reminder data")

    def read(self, reminder_id: str) -> AgentReminder:
        raise AssertionError("today overview must not read reminder details")

    def cancel(self, reminder_id: str) -> AgentReminder:
        self.write_calls += 1
        raise AssertionError("today overview must not cancel reminders")

    def mark_fired(self, reminder_id: str) -> AgentReminder:
        self.write_calls += 1
        raise AssertionError("today overview must not update reminders")


class FakeNoteStore(AgentNoteStore):
    def __init__(self, summaries: list[AgentNoteSummary]) -> None:
        self.summaries = summaries
        self.write_calls = 0

    def create(self, *, content: str, title: str | None = None) -> AgentNote:
        self.write_calls += 1
        raise AssertionError("today overview must not create notes")

    def list_summaries(self) -> list[AgentNoteSummary]:
        return list(self.summaries)

    def read(self, note_id: str) -> AgentNote:
        raise AssertionError("today overview must not read full notes")


def _task(title: str, priority: AgentTaskPriority, minute: int = 0) -> AgentTaskSummary:
    return AgentTaskSummary(
        task_id=f"33333333-3333-4333-8333-3333333333{minute:02d}",
        title=title,
        priority=priority,
        status=TaskStatus.OPEN,
        created_at_utc=datetime(2026, 6, 25, 9, minute, tzinfo=timezone.utc),
    )


def _reminder(message: str, hour: int, status: ReminderStatus = ReminderStatus.SCHEDULED) -> AgentReminderSummary:
    return AgentReminderSummary(
        reminder_id=f"22222222-2222-4222-8222-2222222222{hour:02d}",
        message=message,
        due_at_utc=datetime(2026, 6, 25, hour, 0, tzinfo=timezone.utc),
        status=status,
        safe_summary=message,
    )


def _note(title: str, hour: int, summary: str = "") -> AgentNoteSummary:
    return AgentNoteSummary(
        note_id=f"11111111-1111-4111-8111-1111111111{hour:02d}",
        title=title,
        created_at=datetime(2026, 6, 25, hour, 20),
        safe_summary=summary or title,
    )


def _tool(
    *,
    tasks: list[AgentTaskSummary] | None = None,
    reminders: list[AgentReminderSummary] | None = None,
    notes: list[AgentNoteSummary] | None = None,
) -> tuple[TodayOverviewTool, FakeTaskStore, FakeReminderStore, FakeNoteStore]:
    task_store = FakeTaskStore(tasks or [])
    reminder_store = FakeReminderStore(reminders or [])
    note_store = FakeNoteStore(notes or [])
    return (
        TodayOverviewTool(
            task_store=task_store,
            reminder_store=reminder_store,
            note_store=note_store,
            clock=lambda: NOW,
        ),
        task_store,
        reminder_store,
        note_store,
    )


def test_today_overview_tool_is_read_only_and_formats_today_data():
    tool, task_store, reminder_store, note_store = _tool(
        tasks=[
            _task("复习概率论第二章", AgentTaskPriority.NORMAL, 10),
            _task("完成桌宠 Agent Phase 8", AgentTaskPriority.HIGH, 20),
        ],
        reminders=[
            _reminder("喝水", 14),
            _reminder("站起来活动一下", 16),
            _reminder("明天提醒", 10, ReminderStatus.CANCELLED),
        ],
        notes=[
            _note("数学复习", 13, "完整笔记内容不应显示"),
            _note("英语单词", 12),
            _note("项目记录", 11),
            _note("第四条", 10),
        ],
    )

    result = tool.execute(ToolCall("today-1", "today_overview", {}, ToolRisk.READ_ONLY, False))
    text = format_tool_result(result)

    assert tool.risk is ToolRisk.READ_ONLY
    assert result.success is True
    assert result.data["operation"] == "today_overview"
    assert [task["title"] for task in result.data["tasks"]] == [
        "完成桌宠 Agent Phase 8",
        "复习概率论第二章",
    ]
    assert [reminder["message"] for reminder in result.data["today_reminders"]] == [
        "站起来活动一下"
    ]
    assert [reminder["message"] for reminder in result.data["overdue_reminders"]] == ["喝水"]
    assert len(result.data["recent_notes"]) == 3
    assert "今日概览" in text
    assert "- 高｜完成桌宠 Agent Phase 8" in text
    assert "- 普通｜复习概率论第二章" in text
    assert "- 16:00｜站起来活动一下" in text
    assert "- 14:00｜喝水" in text
    assert "- 数学复习｜今天 13:20" in text
    assert "今天优先完成高优先级待办。" in text
    assert "完整笔记内容不应显示" not in text
    assert "完整笔记内容不应显示" not in repr(result.data)
    assert "task_notes" not in repr(result.data).lower()
    assert task_store.write_calls == 0
    assert reminder_store.write_calls == 0
    assert note_store.write_calls == 0


def test_today_overview_empty_state_is_safe_and_path_free():
    tool, _task_store, _reminder_store, _note_store = _tool()

    result = tool.execute(ToolCall("today-1", "today_overview", {}, ToolRisk.READ_ONLY, False))
    text = format_tool_result(result)

    assert result.success is True
    assert "待办：" in text
    assert "暂无" in text
    assert ".env" not in text
    assert "memory" not in text
    assert "profile" not in text
    assert "chat_history" not in text
    assert "api_key" not in repr(result.data).lower()
