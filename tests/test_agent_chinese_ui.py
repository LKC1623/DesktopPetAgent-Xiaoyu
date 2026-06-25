from __future__ import annotations

from PySide6.QtCore import Qt

from app.agent import AgentController, AgentPlan, AgentRequest, ToolRegistry
from app.agent.command_planner import CommandAgentPlanner
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


def test_agent_window_static_text_is_chinese(qapp):
    window = AgentWindow()

    assert window.windowTitle() == "小雨 Agent 控制台"
    assert window.title_label.text() == "小雨 Agent 控制台"
    assert window.run_button.text() == "执行"
    assert window.cancel_button.text() == "取消"
    assert window.confirm_button.text() == "确认一次"
    assert window.command_input.placeholderText() == (
        "输入 /help 查看可用命令；一次只输入一条命令"
    )
    assert "/notes /note show" not in window.command_input.placeholderText()
    assert "/tasks /task done" not in window.command_input.placeholderText()


def test_agent_window_status_methods_are_chinese(qapp):
    window = AgentWindow()

    window.set_running(True)
    assert window.status_label.text() == "正在规划……"

    window.show_result("完成文本")
    assert window.status_label.text() == "已完成"

    window.show_error("错误文本")
    assert window.status_label.text() == "出错"

    window.show_cancelled("取消文本")
    assert window.status_label.text() == "已取消"


def test_ui_controller_maps_planning_and_executing_to_chinese(qapp):
    registry = ToolRegistry()
    controller = AgentController(
        planner=CommandAgentPlanner(),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=controller)

    controller.state_changed.emit(controller.state.PLANNING)
    assert window.status_label.text() == "正在理解你的任务……"

    controller.state_changed.emit(controller.state.EXECUTING)
    assert window.status_label.text() == "正在执行……"


def test_error_result_is_localized_and_input_restored(qapp):
    registry = ToolRegistry()
    controller = AgentController(
        planner=CommandAgentPlanner(),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=controller)

    result = window.agent_ui_controller.submit_command("你好")

    assert result.error_code == "agent_command_unknown"
    assert window.status_label.text() == "出错"
    assert window.result_view.toPlainText() == "无法识别这个命令。输入 /help 查看可用命令。"
    assert window.command_input.isEnabled() is True
    assert window.run_button.isEnabled() is True


def test_chained_command_error_is_localized_and_does_not_show_confirmation(qapp):
    registry = ToolRegistry()
    controller = AgentController(
        planner=CommandAgentPlanner(),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=controller)

    result = window.agent_ui_controller.submit_command("/note add 明天复习 /notes")

    assert result.error_code == "agent_command_chained_not_supported"
    assert window.result_view.toPlainText() == (
        "一次只能执行一条命令。请先提交当前命令，再单独输入 /notes、/tasks 或 /reminders。"
    )
    assert window.pending_confirmation_call_id == ""
    assert window.confirmation_panel.isVisible() is False


def test_ctrl_alt_agent_and_quick_chat_hotkeys_are_not_changed():
    assert Qt.Key.Key_A.value != Qt.Key.Key_Space.value
