from __future__ import annotations

from datetime import datetime, timezone

from app.agent.models import ToolCall
from app.agent.registry import ToolRegistry
from app.agent.state import ToolRisk
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.tasks.tools import (
    CompleteTaskTool,
    CreateTaskTool,
    ListTasksTool,
    ReadTaskTool,
    TaskHelpTool,
)


NOW = datetime(2026, 6, 25, 9, 30, tzinfo=timezone.utc)


def make_store(tmp_path) -> JsonAgentTaskStore:
    return JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=lambda: "33333333-3333-4333-8333-333333333333",
    )


def test_task_tool_risks_are_explicit(tmp_path):
    store = make_store(tmp_path)

    assert CreateTaskTool(store).risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert CompleteTaskTool(store).risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert ListTasksTool(store).risk is ToolRisk.READ_ONLY
    assert ReadTaskTool(store).risk is ToolRisk.READ_ONLY
    assert TaskHelpTool().risk is ToolRisk.READ_ONLY


def test_create_and_complete_require_registry_confirmation(tmp_path):
    store = make_store(tmp_path)
    registry = ToolRegistry()
    registry.register(CreateTaskTool(store))
    registry.register(CompleteTaskTool(store))
    create_call = ToolCall(
        "task-1",
        "create_task",
        {"title": "复习概率论", "priority": "high"},
        ToolRisk.LOCAL_SIDE_EFFECT,
        True,
    )
    complete_call = ToolCall(
        "done-1",
        "complete_task",
        {"task_id": "33333333-3333-4333-8333-333333333333"},
        ToolRisk.LOCAL_SIDE_EFFECT,
        True,
    )

    create_result = registry.execute(create_call, confirmed=False)
    complete_result = registry.execute(complete_call, confirmed=False)

    assert create_result.error_code == "agent_tool_confirmation_required"
    assert complete_result.error_code == "agent_tool_confirmation_required"
    assert store.list_summaries() == []


def test_confirmed_create_list_read_and_complete_return_safe_data(tmp_path):
    store = make_store(tmp_path)
    create_result = CreateTaskTool(store).execute(
        ToolCall(
            "task-1",
            "create_task",
            {
                "title": "完成 Agent Phase 8",
                "notes": "不要联网",
                "priority": "high",
                "due_hint": "今天",
            },
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )
    list_result = ListTasksTool(store).execute(
        ToolCall("list-1", "list_tasks", {}, ToolRisk.READ_ONLY, False)
    )
    read_result = ReadTaskTool(store).execute(
        ToolCall(
            "read-1",
            "read_task",
            {"task_id": create_result.data["task"]["task_id"]},
            ToolRisk.READ_ONLY,
            False,
        )
    )
    complete_result = CompleteTaskTool(store).execute(
        ToolCall(
            "done-1",
            "complete_task",
            {"task_id": create_result.data["task"]["task_id"]},
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )

    assert create_result.success is True
    assert create_result.safe_summary == "待办已创建。"
    assert list_result.data["tasks"][0]["title"] == "完成 Agent Phase 8"
    assert list_result.data["tasks"][0]["priority"] == "high"
    assert "notes" not in list_result.data["tasks"][0]
    assert read_result.data["task"]["notes"] == "不要联网"
    assert complete_result.safe_summary == "待办已完成。"
    assert store.list_summaries() == []
    assert str(tmp_path) not in repr(create_result.data)
    assert "agent-tasks" not in repr(read_result.data)


def test_task_tools_return_safe_errors(tmp_path):
    store = make_store(tmp_path)
    create_result = CreateTaskTool(store).execute(
        ToolCall(
            "task-1",
            "create_task",
            {"title": "复习概率论", "priority": "urgent"},
            ToolRisk.LOCAL_SIDE_EFFECT,
            True,
        )
    )
    read_result = ReadTaskTool(store).execute(
        ToolCall("read-1", "read_task", {"task_id": "missing"}, ToolRisk.READ_ONLY, False)
    )

    assert create_result.success is False
    assert create_result.error_code == "agent_task_priority_invalid"
    assert read_result.success is False
    assert read_result.error_code == "agent_task_not_found"
    assert "Traceback" not in create_result.safe_summary


def test_create_task_rejects_path_like_arguments(tmp_path):
    tool = CreateTaskTool(make_store(tmp_path))

    assert tool.validate_arguments(
        {"title": "复习", "path": "C:/private/tasks.json"}
    ) == "agent_tool_invalid_arguments"


def test_task_help_is_read_only_and_path_free():
    result = TaskHelpTool().execute(
        ToolCall("help-1", "task_help", {}, ToolRisk.READ_ONLY, False)
    )

    assert result.success is True
    assert result.data["operation"] == "task_help"
    assert "tasks.json" not in result.safe_summary
