from __future__ import annotations

from app.agent.deepseek_planner import planner_tool_schemas
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.reminders.tools import (
    CancelReminderTool,
    CreateReminderTool,
    ListRemindersTool,
)
from app.agent.registry import ToolRegistry
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool


def test_deepseek_schema_excludes_all_reminder_tools(tmp_path):
    from ai.agent_planner_config import AgentPlannerConfig

    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    store = JsonAgentReminderStore(tmp_path / "agent-reminders")
    registry.register(CreateReminderTool(store))
    registry.register(ListRemindersTool(store))
    registry.register(CancelReminderTool(store))

    names = [
        tool["function"]["name"]
        for tool in planner_tool_schemas(
            registry,
            AgentPlannerConfig(note_read_tools_enabled=True, note_create_enabled=True),
        )
    ]

    assert "create_reminder" not in names
    assert "list_reminders" not in names
    assert "cancel_reminder" not in names


def test_reminder_store_does_not_create_files_in_repo_memory(tmp_path):
    from datetime import datetime, timedelta, timezone

    now = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)
    store = JsonAgentReminderStore(tmp_path / "agent-reminders", clock=lambda: now)
    reminder = store.create(message="只写测试目录", due_at_utc=now + timedelta(seconds=10))

    assert reminder.reminder_id
    assert not (tmp_path / "memory" / "chat_history.json").exists()


def test_agent_runtime_code_does_not_import_voice_or_task_scheduler():
    import app.agent.reminders.scheduler as scheduler
    import app.agent.reminders.tools as tools

    assert "app.voice" not in repr(scheduler.__dict__)
    assert "schtasks" not in repr(tools.__dict__).lower()
