from __future__ import annotations

from datetime import datetime, timezone

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.localization import format_tool_result
from app.agent.models import ToolCall
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.state import ToolRisk
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.tools.status import AgentStatusTool


NOW = datetime(2026, 6, 25, 9, 30, tzinfo=timezone.utc)


def make_status_tool(tmp_path, task_store) -> AgentStatusTool:
    registry = ToolRegistry()
    tool = AgentStatusTool(
        registry=registry,
        note_store=JsonAgentNoteStore(tmp_path / "agent-notes"),
        reminder_store=JsonAgentReminderStore(tmp_path / "agent-reminders"),
        task_store=task_store,
        planner_config=AgentPlannerConfig(),
    )
    registry.register(tool)
    return tool


def test_status_includes_open_task_count_and_recent_three_without_notes(tmp_path):
    task_store = JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=iter(
            [
                "33333333-3333-4333-8333-333333333331",
                "33333333-3333-4333-8333-333333333332",
                "33333333-3333-4333-8333-333333333333",
                "33333333-3333-4333-8333-333333333334",
            ]
        ).__next__,
    )
    first = task_store.create(title="第一条", notes="完整备注不应显示")
    task_store.create(title="第二条", priority="high")
    task_store.create(title="第三条", priority="low")
    task_store.create(title="第四条")
    task_store.complete(first.task_id)
    tool = make_status_tool(tmp_path, task_store)

    result = tool.execute(ToolCall("status-1", "agent_status", {}, ToolRisk.READ_ONLY, False))
    text = format_tool_result(result)

    assert result.data["open_task_count"] == 3
    assert len(result.data["recent_tasks"]) == 3
    assert "待办：3 条" in text
    assert "第四条" in text
    assert "第三条" in text
    assert "第二条" in text
    assert "第一条" not in text
    assert "完整备注不应显示" not in text
    assert str(tmp_path) not in text
    assert "agent-tasks" not in text


def test_status_without_task_store_remains_offline_and_empty(tmp_path):
    tool = AgentStatusTool(
        registry=ToolRegistry(),
        note_store=JsonAgentNoteStore(tmp_path / "agent-notes"),
        reminder_store=JsonAgentReminderStore(tmp_path / "agent-reminders"),
        planner_config=AgentPlannerConfig(),
    )

    result = tool.execute(ToolCall("status-1", "agent_status", {}, ToolRisk.READ_ONLY, False))

    assert result.success is True
    assert result.data["open_task_count"] == 0
    assert result.data["recent_tasks"] == []
