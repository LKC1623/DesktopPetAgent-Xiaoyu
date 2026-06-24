from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.agent.models import ToolCall
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.reminders.tools import (
    CancelReminderTool,
    CreateReminderTool,
    ListRemindersTool,
)
from app.agent.state import ToolRisk


NOW = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)


def make_store(tmp_path) -> JsonAgentReminderStore:
    return JsonAgentReminderStore(
        tmp_path / "agent-reminders",
        clock=lambda: NOW,
        uuid_factory=lambda: "22222222-2222-4222-8222-222222222222",
    )


def test_reminder_tool_risks_are_explicit(tmp_path):
    store = make_store(tmp_path)

    assert CreateReminderTool(store).risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert ListRemindersTool(store).risk is ToolRisk.READ_ONLY
    assert CancelReminderTool(store).risk is ToolRisk.LOCAL_SIDE_EFFECT


def test_create_and_cancel_require_registry_confirmation(tmp_path):
    store = make_store(tmp_path)
    registry = ToolRegistry()
    registry.register(CreateReminderTool(store))
    registry.register(CancelReminderTool(store))
    create_call = ToolCall(
        "reminder-1",
        "create_reminder",
        {"message": "休息一下", "delay_seconds": 600, "duration_text": "10m"},
        ToolRisk.LOCAL_SIDE_EFFECT,
        True,
    )
    cancel_call = ToolCall(
        "cancel-1",
        "cancel_reminder",
        {"reminder_id": "22222222-2222-4222-8222-222222222222"},
        ToolRisk.LOCAL_SIDE_EFFECT,
        True,
    )

    create_result = registry.execute(create_call, confirmed=False)
    cancel_result = registry.execute(cancel_call, confirmed=False)

    assert create_result.error_code == "agent_tool_confirmation_required"
    assert cancel_result.error_code == "agent_tool_confirmation_required"
    assert store.list_summaries() == []


def test_confirmed_create_list_and_cancel_return_safe_data(tmp_path):
    store = make_store(tmp_path)
    create_result = CreateReminderTool(store).execute(
        ToolCall(
            "reminder-1",
            "create_reminder",
            {"message": "休息一下", "delay_seconds": 600, "duration_text": "10m"},
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )
    list_result = ListRemindersTool(store).execute(
        ToolCall("list-1", "list_reminders", {}, ToolRisk.READ_ONLY, False)
    )
    cancel_result = CancelReminderTool(store).execute(
        ToolCall(
            "cancel-1",
            "cancel_reminder",
            {"reminder_id": create_result.data["reminder"]["reminder_id"]},
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )

    assert create_result.success is True
    assert create_result.safe_summary == "提醒已创建：将在 10 分钟后提醒你。"
    assert list_result.data["reminders"][0]["message"] == "休息一下"
    assert cancel_result.safe_summary == "提醒已取消。"
    assert str(tmp_path) not in repr(create_result.data)
    assert "agent-reminders" not in repr(list_result.data)


def test_missing_reminder_cancel_returns_safe_error(tmp_path):
    result = CancelReminderTool(make_store(tmp_path)).execute(
        ToolCall(
            "cancel-1",
            "cancel_reminder",
            {"reminder_id": "22222222-2222-4222-8222-999999999999"},
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )

    assert result.success is False
    assert result.error_code == "agent_reminder_not_found"
    assert "Traceback" not in result.safe_summary
