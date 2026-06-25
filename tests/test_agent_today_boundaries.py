from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_client import LLMMessage
from app.agent.deepseek_planner import planner_tool_schemas
from app.agent.registry import ToolRegistry
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.tools.today import TodayOverviewTool
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.tasks.store import JsonAgentTaskStore
from test_agent_app_integration import FakeAgentUiController
from test_controller import RecordingClient, build_controller, wait_until


def test_deepseek_schema_does_not_include_today_overview(tmp_path):
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    registry.register(
        TodayOverviewTool(
            task_store=JsonAgentTaskStore(tmp_path / "agent-tasks"),
            reminder_store=JsonAgentReminderStore(tmp_path / "agent-reminders"),
            note_store=JsonAgentNoteStore(tmp_path / "agent-notes"),
        )
    )

    names = [
        tool["function"]["name"]
        for tool in planner_tool_schemas(registry, AgentPlannerConfig())
    ]

    assert names == ["calculator", "current_time", "list_capabilities"]
    assert "today_overview" not in names


def test_chat_window_today_text_does_not_open_agent_or_call_today(qapp, tmp_path):
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        agent_ui_controller=agent_ui,
    )
    controller.chat_window.input_edit.setPlainText("/today")

    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert agent_ui.show_calls == 0
    assert client.calls[0][-1] == LLMMessage(role="user", content="/today")
    controller.desktop_pet_window.hide()


def test_quick_chat_today_text_does_not_open_agent_or_call_today(qapp, tmp_path):
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        agent_ui_controller=agent_ui,
    )

    controller.submit_user_message("/today", source="quick_chat")
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert agent_ui.show_calls == 0
    assert client.calls[0][-1] == LLMMessage(role="user", content="/today")
    controller.desktop_pet_window.hide()
