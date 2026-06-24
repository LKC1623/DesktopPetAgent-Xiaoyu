from __future__ import annotations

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

    def __init__(self, store: AgentNoteStore) -> None:
        self._store = store

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            note = self._store.create(content=str(call.arguments.get("content") or ""))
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
