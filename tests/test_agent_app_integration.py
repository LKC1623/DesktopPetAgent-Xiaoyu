from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt

from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_config import LLMConfig
from app.agent import AgentRequest
from app.global_hotkey import AGENT_HOTKEY_ID, DEFAULT_HOTKEY_ID, WM_HOTKEY
from test_controller import (
    RecordingClient,
    build_controller,
    build_fake_hotkey_manager,
    wait_until,
)


class FakeAgentUiController(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.show_calls = 0
        self.cancel_calls = 0

    def show_window(self) -> None:
        self.show_calls += 1

    def cancel(self) -> None:
        self.cancel_calls += 1


def test_agent_hotkey_opens_agent_console_without_quick_chat(qapp, tmp_path):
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
        AGENT_HOTKEY_ID,
    )

    assert agent_ui.show_calls == 1
    assert not controller.quick_chat_window.isVisible()
    controller.desktop_pet_window.hide()


def test_quick_chat_hotkey_does_not_open_agent_console(qapp, tmp_path):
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

    assert agent_ui.show_calls == 0
    assert controller.quick_chat_window.isVisible()
    controller.desktop_pet_window.hide()


def test_main_chat_send_does_not_open_agent_console(qapp, tmp_path):
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        agent_ui_controller=agent_ui,
    )
    controller.chat_window.input_edit.setPlainText("text only")

    controller.chat_window.send_current_message()
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert len(client.calls) == 1
    assert agent_ui.show_calls == 0


def test_quick_chat_send_does_not_open_agent_console(qapp, tmp_path):
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        agent_ui_controller=agent_ui,
    )
    controller.quick_chat_window.input_edit.setText("quick text only")

    QTest.keyClick(controller.quick_chat_window.input_edit, Qt.Key.Key_Return)
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert len(client.calls) == 1
    assert agent_ui.show_calls == 0


def test_agent_hotkey_does_not_submit_chat_text(qapp, tmp_path):
    hotkey_manager, _, _ = build_fake_hotkey_manager(qapp)
    client = RecordingClient()
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        client,
        global_hotkey_manager=hotkey_manager,
        agent_ui_controller=agent_ui,
    )
    controller.start()
    controller.chat_window.input_edit.setPlainText("draft")

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        AGENT_HOTKEY_ID,
    )

    assert agent_ui.show_calls == 1
    assert client.calls == []
    assert controller.chat_window.input_edit.toPlainText() == "draft"
    controller.desktop_pet_window.hide()


def test_application_quit_cancels_agent_console(qapp, tmp_path):
    agent_ui = FakeAgentUiController()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        agent_ui_controller=agent_ui,
    )

    qapp.aboutToQuit.emit()

    assert agent_ui.cancel_calls == 1
    controller.desktop_pet_window.hide()


def test_app_controller_injects_agent_planner_config_into_default_console(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        agent_planner_config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            model="agent-model",
        ),
        llm_config=LLMConfig(
            provider="deepseek",
            raw_provider="deepseek",
            deepseek_api_key="",
            deepseek_model="llm-model",
        ),
    )

    router = controller.agent_ui_controller.planner_router

    assert router.config.natural_language_enabled is True
    assert router.config.provider == "deepseek"
    assert router.is_async_planning_request(AgentRequest(prompt="现在几点？")) is True
    controller.desktop_pet_window.hide()


def test_enabled_deepseek_without_key_reports_missing_key_not_disabled(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        RecordingClient(),
        agent_planner_config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
        ),
        llm_config=LLMConfig(
            provider="deepseek",
            raw_provider="deepseek",
            deepseek_api_key="",
            deepseek_model="llm-model",
        ),
    )

    plan = controller.agent_ui_controller.planner_router.plan(
        AgentRequest(prompt="现在几点？")
    )

    assert plan.error_code == "deepseek_missing_api_key"
    assert "TEST_KEY" not in plan.safe_summary
    controller.desktop_pet_window.hide()
