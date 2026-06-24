from __future__ import annotations

from datetime import datetime

from app.agent.controller import AgentController
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentRequest
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


def make_note_controller(tmp_path) -> tuple[AgentController, JsonAgentNoteStore]:
    store = JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: datetime(2026, 6, 24, 16, 20, 0),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )
    registry = ToolRegistry()
    registry.register(CreateNoteTool(store))
    registry.register(ListNotesTool(store))
    registry.register(ReadNoteTool(store))
    return AgentController(planner=CommandAgentPlanner(), registry=registry), store


def test_note_add_waits_for_exact_one_time_confirmation(tmp_path):
    controller, store = make_note_controller(tmp_path)

    pending = controller.run(AgentRequest(prompt="/note add 明天下午复习数学第二章"))
    wrong = controller.confirm("wrong-call")
    saved = controller.confirm("command-1")
    repeated = controller.confirm("command-1")

    assert pending.error_code == "agent_confirmation_required"
    assert wrong.error_code == "agent_confirmation_invalid"
    assert saved.success is True
    assert repeated.error_code == "agent_confirmation_invalid"
    assert len(store.list_summaries()) == 1


def test_reject_and_cancel_invalidate_pending_note_confirmation(tmp_path):
    controller, store = make_note_controller(tmp_path)

    controller.run(AgentRequest(prompt="/note add 第一条"))
    rejected = controller.reject("command-1")
    late_after_reject = controller.confirm("command-1")
    controller.run(AgentRequest(prompt="/note add 第二条"))
    controller.cancel()
    late_after_cancel = controller.confirm("command-1")

    assert rejected.error_code == "agent_confirmation_rejected"
    assert late_after_reject.error_code == "agent_confirmation_invalid"
    assert late_after_cancel.error_code == "agent_confirmation_invalid"
    assert store.list_summaries() == []


def test_closing_agent_window_invalidates_pending_note_confirmation(qapp, tmp_path):
    controller, store = make_note_controller(tmp_path)
    window = AgentWindow()
    ui = AgentUiController(window=window, agent_controller=controller)

    ui.submit_command("/note add 关闭窗口后不能保存")
    window.closed.emit()
    result = ui.confirm("command-1")

    assert result.error_code == "agent_confirmation_invalid"
    assert store.list_summaries() == []


def test_note_confirmation_prompt_is_localized_and_path_free(qapp, tmp_path):
    controller, _store = make_note_controller(tmp_path)
    window = AgentWindow()
    ui = AgentUiController(window=window, agent_controller=controller)

    ui.submit_command("/note add 明天下午复习数学第二章")

    prompt = window.confirmation_label.text()
    assert "准备保存一条本地笔记" in prompt
    assert "内容长度：11" in prompt
    assert "内容预览：明天下午复习数学第二章" in prompt
    assert "风险：会在本机创建数据" in prompt
    assert str(tmp_path) not in prompt
    assert "create_note" not in prompt
