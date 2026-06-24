from __future__ import annotations

from datetime import datetime, timezone

from app.agent.command_planner import CommandAgentPlanner
from app.agent.controller import AgentController
from app.agent.models import AgentRequest
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.reminders.tools import (
    CancelReminderTool,
    CreateReminderTool,
    ListRemindersTool,
    ReminderHelpTool,
)
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


NOW = datetime(2026, 6, 24, 8, 20, tzinfo=timezone.utc)


def make_controller(tmp_path) -> tuple[AgentController, JsonAgentReminderStore]:
    store = JsonAgentReminderStore(
        tmp_path / "agent-reminders",
        clock=lambda: NOW,
        uuid_factory=lambda: "22222222-2222-4222-8222-222222222222",
    )
    registry = ToolRegistry()
    registry.register(CreateReminderTool(store))
    registry.register(ListRemindersTool(store))
    registry.register(CancelReminderTool(store))
    registry.register(ReminderHelpTool())
    return AgentController(planner=CommandAgentPlanner(), registry=registry), store


def test_create_reminder_waits_for_exact_one_time_confirmation(tmp_path):
    controller, store = make_controller(tmp_path)

    pending = controller.run(AgentRequest(prompt="/remind 10m 休息一下"))
    wrong = controller.confirm("wrong-call")
    saved = controller.confirm("command-1")
    repeated = controller.confirm("command-1")

    assert pending.error_code == "agent_confirmation_required"
    assert wrong.error_code == "agent_confirmation_invalid"
    assert saved.success is True
    assert repeated.error_code == "agent_confirmation_invalid"
    assert len(store.list_summaries()) == 1


def test_reject_cancel_and_close_do_not_create_reminders(qapp, tmp_path):
    controller, store = make_controller(tmp_path)
    window = AgentWindow()
    ui = AgentUiController(window=window, agent_controller=controller)

    ui.submit_command("/remind 10m 第一条")
    ui.reject("command-1")
    ui.submit_command("/remind 10m 第二条")
    ui.cancel()
    ui.submit_command("/remind 10m 第三条")
    window.closed.emit()

    assert store.list_summaries() == []


def test_cancel_reminder_requires_separate_confirmation(tmp_path):
    controller, store = make_controller(tmp_path)
    controller.run(AgentRequest(prompt="/remind 10m 休息一下"))
    controller.confirm("command-1")
    reminder_id = store.list_summaries()[0].reminder_id

    pending = controller.run(AgentRequest(prompt=f"/remind cancel {reminder_id}"))
    assert pending.error_code == "agent_confirmation_required"
    assert store.read(reminder_id).status.value == "scheduled"

    result = controller.confirm("command-1")

    assert result.success is True
    assert store.read(reminder_id).status.value == "cancelled"


def test_cancel_confirmation_cannot_authorize_another_reminder(tmp_path):
    controller, store = make_controller(tmp_path)
    controller.run(AgentRequest(prompt="/remind 10m 休息一下"))
    controller.confirm("command-1")
    reminder_id = store.list_summaries()[0].reminder_id
    controller.run(AgentRequest(prompt=f"/remind cancel {reminder_id}"))

    wrong = controller.confirm("other-call")

    assert wrong.error_code == "agent_confirmation_invalid"
    assert store.read(reminder_id).status.value == "scheduled"


def test_reminder_confirmation_prompt_is_localized_and_path_free(qapp, tmp_path):
    controller, _store = make_controller(tmp_path)
    window = AgentWindow()
    ui = AgentUiController(window=window, agent_controller=controller)

    ui.submit_command("/remind 10m 休息一下")

    prompt = window.confirmation_label.text()
    assert "准备创建一条本地提醒" in prompt
    assert "提醒内容：休息一下" in prompt
    assert "触发时间：10 分钟后" in prompt
    assert "风险：会在本机保存提醒" in prompt
    assert str(tmp_path) not in prompt
    assert "create_reminder" not in prompt
