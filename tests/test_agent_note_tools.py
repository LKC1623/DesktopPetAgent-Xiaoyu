from __future__ import annotations

from datetime import datetime

from app.agent.models import ToolCall
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry
from app.agent.state import ToolRisk


def make_store(tmp_path) -> JsonAgentNoteStore:
    return JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: datetime(2026, 6, 24, 16, 20, 0),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )


def test_note_tool_risks_are_explicit():
    store = make_store(__import__("pathlib").Path("."))

    assert CreateNoteTool(store).risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert ListNotesTool(store).risk is ToolRisk.READ_ONLY
    assert ReadNoteTool(store).risk is ToolRisk.READ_ONLY


def test_create_note_requires_registry_confirmation(tmp_path):
    store = make_store(tmp_path)
    registry = ToolRegistry()
    registry.register(CreateNoteTool(store))
    call = ToolCall(
        call_id="note-1",
        tool_name="create_note",
        arguments={"content": "明天下午复习数学第二章"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )

    result = registry.execute(call, confirmed=False)

    assert result.error_code == "agent_tool_confirmation_required"
    assert store.list_summaries() == []


def test_confirmed_create_list_and_read_return_safe_note_data(tmp_path):
    store = make_store(tmp_path)
    create_tool = CreateNoteTool(store)
    list_tool = ListNotesTool(store)
    read_tool = ReadNoteTool(store)
    create_call = ToolCall(
        call_id="note-1",
        tool_name="create_note",
        arguments={"content": "明天下午复习数学第二章"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )

    create_result = create_tool.execute(create_call)
    list_result = list_tool.execute(
        ToolCall("list-1", "list_notes", {}, ToolRisk.READ_ONLY, False)
    )
    read_result = read_tool.execute(
        ToolCall(
            "read-1",
            "read_note",
            {"note_id": create_result.data["note"]["note_id"]},
            ToolRisk.READ_ONLY,
            False,
        )
    )

    assert create_result.success is True
    assert create_result.safe_summary == "笔记已保存。"
    assert list_result.data["notes"][0]["title"] == "明天下午复习数学第二章"
    assert read_result.data["note"]["content"] == "明天下午复习数学第二章"
    assert str(tmp_path) not in repr(create_result.data)
    assert "agent-notes" not in repr(read_result.data)


def test_missing_note_returns_safe_error(tmp_path):
    result = ReadNoteTool(make_store(tmp_path)).execute(
        ToolCall(
            "read-1",
            "read_note",
            {"note_id": "11111111-1111-4111-8111-999999999999"},
            ToolRisk.READ_ONLY,
            False,
        )
    )

    assert result.success is False
    assert result.error_code == "agent_note_not_found"
    assert "Traceback" not in result.safe_summary
