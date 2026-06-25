from __future__ import annotations

from collections.abc import Mapping

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.state import ToolRisk
from app.agent.tasks.store import AgentTaskStore, AgentTaskStoreError


class CreateTaskTool(AgentTool):
    name = "create_task"
    description = "Create a sandboxed local Agent task."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    timeout_seconds = 2.0
    argument_schema = {"title": str}
    optional_argument_schema = {
        "notes": str,
        "priority": str,
        "due_hint": str,
    }

    def __init__(self, store: AgentTaskStore) -> None:
        self._store = store

    def validate_arguments(self, arguments: Mapping[str, object]) -> str:
        allowed_names = {"title", "notes", "priority", "due_hint"}
        actual_names = set(arguments)
        if "title" not in actual_names or not actual_names.issubset(allowed_names):
            return "agent_tool_invalid_arguments"
        for optional_name in allowed_names:
            if optional_name in arguments and not isinstance(arguments[optional_name], str):
                return "agent_tool_invalid_arguments"
        return ""

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            task = self._store.create(
                title=str(call.arguments.get("title") or ""),
                notes=str(call.arguments.get("notes") or ""),
                priority=str(call.arguments.get("priority") or "normal"),
                due_hint=str(call.arguments.get("due_hint") or ""),
            )
        except AgentTaskStoreError as error:
            return _task_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="待办已创建。",
            data={"operation": "create_task", "task": task.to_safe_dict()},
        )


class ListTasksTool(AgentTool):
    name = "list_tasks"
    description = "List open local Agent tasks."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def __init__(self, store: AgentTaskStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            tasks = [summary.to_safe_dict() for summary in self._store.list_summaries()]
        except AgentTaskStoreError as error:
            return _task_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"Listed {len(tasks)} tasks.",
            data={"operation": "list_tasks", "tasks": tasks},
        )


class ReadTaskTool(AgentTool):
    name = "read_task"
    description = "Read one local Agent task by task_id."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {"task_id": str}

    def __init__(self, store: AgentTaskStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            task = self._store.read(str(call.arguments.get("task_id") or ""))
        except AgentTaskStoreError as error:
            return _task_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=task.title,
            data={"operation": "read_task", "task": task.to_safe_dict()},
        )


class CompleteTaskTool(AgentTool):
    name = "complete_task"
    description = "Mark one local Agent task as completed."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    timeout_seconds = 1.0
    argument_schema = {"task_id": str}

    def __init__(self, store: AgentTaskStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            task = self._store.complete(str(call.arguments.get("task_id") or ""))
        except AgentTaskStoreError as error:
            return _task_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="待办已完成。",
            data={"operation": "complete_task", "task": task.to_safe_dict()},
        )


class TaskHelpTool(AgentTool):
    name = "task_help"
    description = "Show local task command help."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def execute(self, call: ToolCall) -> ToolResult:
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="待办命令：/task add 复习概率论第二章",
            data={"operation": "task_help"},
        )


def _task_error(call_id: str, error_code: str) -> ToolResult:
    return ToolResult(
        call_id=call_id,
        success=False,
        safe_summary="Task tool failed safely.",
        error_code=error_code,
    )
