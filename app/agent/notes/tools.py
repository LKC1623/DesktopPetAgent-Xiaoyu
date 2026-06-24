from __future__ import annotations

from collections.abc import Mapping

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.notes.store import AgentNoteStore, AgentNoteStoreError
from app.agent.state import ToolRisk


class CreateNoteTool(AgentTool):
    name = "create_note"
    description = "Create a local Agent note."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    timeout_seconds = 2.0
    argument_schema = {"content": str}
    optional_argument_schema = {"title": str}

    def __init__(self, store: AgentNoteStore) -> None:
        self._store = store

    def validate_arguments(self, arguments: Mapping[str, object]) -> str:
        allowed_names = {"content", "title"}
        actual_names = set(arguments)
        if "content" not in actual_names or not actual_names.issubset(allowed_names):
            return "agent_tool_invalid_arguments"
        if not isinstance(arguments.get("content"), str):
            return "agent_tool_invalid_arguments"
        if "title" in arguments and not isinstance(arguments.get("title"), str):
            return "agent_tool_invalid_arguments"
        return ""

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            raw_title = call.arguments.get("title")
            note = self._store.create(
                content=str(call.arguments.get("content") or ""),
                title=str(raw_title) if isinstance(raw_title, str) else None,
            )
        except AgentNoteStoreError as error:
            return _note_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="笔记已保存。",
            data={"operation": "create_note", "note": note.to_safe_dict()},
        )


class ListNotesTool(AgentTool):
    name = "list_notes"
    description = "List local Agent notes."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {}

    def __init__(self, store: AgentNoteStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            notes = [summary.to_safe_dict() for summary in self._store.list_summaries()]
        except AgentNoteStoreError as error:
            return _note_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"Listed {len(notes)} notes.",
            data={"notes": notes},
        )


class ReadNoteTool(AgentTool):
    name = "read_note"
    description = "Read one local Agent note by note_id."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {"note_id": str}

    def __init__(self, store: AgentNoteStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        note_id = str(call.arguments.get("note_id") or "")
        try:
            note = self._store.read(note_id)
        except AgentNoteStoreError as error:
            return _note_error(call.call_id, error.error_code)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=note.title,
            data={"operation": "read_note", "note": note.to_safe_dict()},
        )


def _note_error(call_id: str, error_code: str) -> ToolResult:
    return ToolResult(
        call_id=call_id,
        success=False,
        safe_summary="Note tool failed safely.",
        error_code=error_code,
    )
