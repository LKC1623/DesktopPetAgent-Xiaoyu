from __future__ import annotations

from app.agent.deepseek_planner import read_only_tool_schemas
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool


def test_deepseek_planner_schema_excludes_all_note_tools(tmp_path):
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    store = JsonAgentNoteStore(tmp_path / "agent-notes")
    registry.register(CreateNoteTool(store))
    registry.register(ListNotesTool(store))
    registry.register(ReadNoteTool(store))

    tool_names = [tool["function"]["name"] for tool in read_only_tool_schemas(registry)]

    assert tool_names == ["calculator", "current_time", "list_capabilities"]
    assert "create_note" not in tool_names
    assert "list_notes" not in tool_names
    assert "read_note" not in tool_names


def test_note_store_does_not_create_files_in_repo_memory(tmp_path):
    store = JsonAgentNoteStore(tmp_path / "agent-notes")
    note = store.create(content="只写测试隔离目录")

    assert note.note_id
    assert not (tmp_path / "memory" / "chat_history.json").exists()
