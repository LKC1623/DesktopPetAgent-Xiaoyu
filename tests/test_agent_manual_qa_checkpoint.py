from __future__ import annotations

from datetime import datetime, timezone

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.command_planner import CommandAgentPlanner
from app.agent.controller import AgentController
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.reminders.tools import (
    CancelReminderTool,
    CreateReminderTool,
    ListRemindersTool,
)
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.tasks.tools import (
    CompleteTaskTool,
    CreateTaskTool,
    ListTasksTool,
    ReadTaskTool,
)
from app.agent.tools.status import AgentStatusTool
from app.agent.tools.today import TodayOverviewTool
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow
from ai.llm_client import LLMMessage
from app.global_hotkey import AGENT_HOTKEY_ID, DEFAULT_HOTKEY_ID, WM_HOTKEY
from test_agent_app_integration import FakeAgentUiController
from test_controller import (
    RecordingClient,
    build_controller,
    build_fake_hotkey_manager,
    wait_until,
)


NOW = datetime(2026, 6, 24, 15, 0, 0, tzinfo=timezone.utc)


def _make_agent_ui(qapp, tmp_path):
    task_ids = iter(
        [
            "22222222-2222-4222-8222-222222222221",
            "22222222-2222-4222-8222-222222222222",
        ]
    )
    note_store = JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: NOW.replace(tzinfo=None),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )
    task_store = JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=lambda: next(task_ids),
    )
    reminder_store = JsonAgentReminderStore(
        tmp_path / "agent-reminders",
        clock=lambda: NOW,
        uuid_factory=lambda: "33333333-3333-4333-8333-333333333333",
    )
    registry = ToolRegistry()
    registry.register(CreateNoteTool(note_store))
    registry.register(ListNotesTool(note_store))
    registry.register(ReadNoteTool(note_store))
    registry.register(CreateTaskTool(task_store))
    registry.register(ListTasksTool(task_store))
    registry.register(ReadTaskTool(task_store))
    registry.register(CompleteTaskTool(task_store))
    registry.register(CreateReminderTool(reminder_store))
    registry.register(ListRemindersTool(reminder_store))
    registry.register(CancelReminderTool(reminder_store))
    registry.register(
        TodayOverviewTool(
            task_store=task_store,
            reminder_store=reminder_store,
            note_store=note_store,
            clock=lambda: NOW,
        )
    )
    registry.register(
        AgentStatusTool(
            registry=registry,
            note_store=note_store,
            reminder_store=reminder_store,
            task_store=task_store,
            planner_config=AgentPlannerConfig(),
            api_key_configured=False,
        )
    )
    controller = AgentController(planner=CommandAgentPlanner(), registry=registry)
    ui = AgentUiController(window=AgentWindow(), agent_controller=controller)
    return ui, note_store, task_store, reminder_store


def test_agent_console_status_and_today_reflect_confirmed_local_items(qapp, tmp_path):
    ui, _note_store, task_store, reminder_store = _make_agent_ui(qapp, tmp_path)
    task_store.create(
        title="带备注待办",
        notes="PRIVATE_TASK_NOTES API_KEY=.env memory/profile/chat_history C:/private",
    )

    ui.submit_command("/note add 数学复习\nPRIVATE_FULL_NOTE_BODY .env memory/profile")
    ui.confirm("command-1")
    ui.submit_command("/task add high 完成桌宠 Agent Phase 9.5")
    ui.confirm("command-1")
    ui.submit_command("/remind 10m 站起来活动一下")
    ui.confirm("command-1")

    status = ui.submit_command("/status")
    status_text = ui.window.result_view.toPlainText()
    today = ui.submit_command("/today")
    today_text = ui.window.result_view.toPlainText()

    assert status.success is True
    assert today.success is True
    assert "笔记：1 条" in status_text
    assert "待处理提醒：1 条" in status_text
    assert "待办：2 条" in status_text
    assert "高｜完成桌宠 Agent Phase 9.5" in today_text
    assert "普通｜带备注待办" in today_text
    assert "15:10｜站起来活动一下" in today_text
    assert "数学复习｜今天 15:00" in today_text
    assert "PRIVATE_FULL_NOTE_BODY" not in status_text + today_text
    assert "PRIVATE_TASK_NOTES" not in status_text + today_text
    assert ".env" not in status_text + today_text
    assert "memory/profile" not in status_text + today_text
    assert "chat_history" not in status_text + today_text
    assert "C:/private" not in status_text + today_text
    assert "API_KEY" not in status_text + today_text

    task_id = next(
        task.task_id
        for task in task_store.list_summaries()
        if task.title == "完成桌宠 Agent Phase 9.5"
    )
    ui.submit_command(f"/task done {task_id}")
    ui.confirm("command-1")
    ui.submit_command(f"/remind cancel {reminder_store.list_summaries()[0].reminder_id}")
    ui.confirm("command-1")

    ui.submit_command("/today")
    updated_today_text = ui.window.result_view.toPlainText()

    assert "完成桌宠 Agent Phase 9.5" not in updated_today_text
    assert "站起来活动一下" not in updated_today_text


def test_today_and_status_tool_results_do_not_write_to_stores(qapp, tmp_path):
    ui, note_store, task_store, reminder_store = _make_agent_ui(qapp, tmp_path)
    note_store.create(content="数学复习\nPRIVATE_NOTE_CONTENT")
    task_store.create(title="今日任务", notes="PRIVATE_TASK_NOTES")
    reminder_store.create(
        message="今天提醒",
        due_at_utc=datetime(2026, 6, 24, 16, 30, 0, tzinfo=timezone.utc),
    )
    counts_before = (
        len(note_store.list_summaries()),
        len(task_store.list_summaries()),
        len(reminder_store.list_summaries()),
    )

    ui.submit_command("/status")
    ui.submit_command("/today")

    assert counts_before == (
        len(note_store.list_summaries()),
        len(task_store.list_summaries()),
        len(reminder_store.list_summaries()),
    )


def test_chat_and_quick_chat_slash_text_stay_outside_agent(qapp, tmp_path):
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        agent_ui_controller=agent_ui,
    )

    controller.chat_window.input_edit.setPlainText("/task add 不应进入 Agent")
    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    controller.submit_user_message("/note add 不应进入 Agent", source="quick_chat")
    wait_until(qapp, lambda: len(client.calls) == 2)

    assert agent_ui.show_calls == 0
    assert client.calls[0][-1] == LLMMessage(
        role="user",
        content="/task add 不应进入 Agent",
    )
    assert client.calls[1][-1] == LLMMessage(
        role="user",
        content="/note add 不应进入 Agent",
    )
    controller.desktop_pet_window.hide()


def test_agent_and_quick_chat_hotkeys_remain_separate(qapp, tmp_path):
    hotkey_manager, _, _ = build_fake_hotkey_manager(qapp)
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        global_hotkey_manager=hotkey_manager,
        agent_ui_controller=agent_ui,
    )
    controller.start()

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )
    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        AGENT_HOTKEY_ID,
    )

    assert controller.quick_chat_window.isVisible()
    assert agent_ui.show_calls == 1
    controller.desktop_pet_window.hide()
    hotkey_manager.unregister()
