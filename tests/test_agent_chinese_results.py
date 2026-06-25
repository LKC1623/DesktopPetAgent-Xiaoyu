from __future__ import annotations

from datetime import datetime

from app.agent import AgentController, AgentRequest, ToolRegistry
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentPlan
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


def make_window_with_tools(clock_time: datetime | None = None) -> AgentWindow:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool(clock=lambda: clock_time or datetime(2026, 6, 24, 14, 30, 5)))
    registry.register(ListCapabilitiesTool(registry))
    controller = AgentController(planner=CommandAgentPlanner(), registry=registry)
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=controller)
    return window


def test_calculator_result_is_chinese(qapp):
    window = make_window_with_tools()

    window.agent_ui_controller.submit_command("/calc 18 * (35 + 7)")

    assert window.result_view.toPlainText() == "计算结果：756"


def test_calculator_errors_are_chinese(qapp):
    window = make_window_with_tools()

    window.agent_ui_controller.submit_command("/calc 1 / 0")

    assert window.result_view.toPlainText() == "不能除以零。"


def test_current_time_result_is_chinese(qapp):
    window = make_window_with_tools(datetime(2026, 6, 24, 14, 30, 5))

    window.agent_ui_controller.submit_command("/time")

    assert window.result_view.toPlainText() == "当前时间：2026年6月24日 14:30:05"


def test_capabilities_result_is_chinese(qapp):
    window = make_window_with_tools()

    window.agent_ui_controller.submit_command("/tools")

    assert window.result_view.toPlainText().splitlines() == [
        "我目前可以：",
        "- 计算基础算式",
        "- 查看当前本地时间",
        "- 列出当前可用能力",
    ]


def test_help_result_is_chinese(qapp):
    window = make_window_with_tools()

    window.agent_ui_controller.submit_command("/help")

    assert window.result_view.toPlainText().splitlines() == [
        "可用命令：",
        "/calc <算式>",
        "/time",
        "/tools",
        "/status",
        "/today",
        "/note add <内容>",
        "/notes",
        "/note show <note_id>",
        "/task add <内容>",
        "/tasks",
        "/task show <task_id>",
        "/task done <task_id>",
        "/remind 10m <内容>",
        "/reminders",
        "/remind cancel <reminder_id>",
        "/help",
        "",
        "提示：",
        "一次只输入一条命令。创建后请先用 /notes、/tasks 或 /reminders 查看 ID，再用 show/done/cancel 命令操作。",
    ]


def test_no_supported_tool_boundary_message_is_chinese(qapp):
    class NoToolPlanner(CommandAgentPlanner):
        def plan(self, request: AgentRequest) -> AgentPlan:
            return AgentPlan(
                error_code="agent_no_supported_tool",
                safe_summary="provider free text should not appear",
            )

    registry = ToolRegistry()
    controller = AgentController(planner=NoToolPlanner(), registry=registry)
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=controller)

    window.agent_ui_controller.submit_command("你好")

    assert window.result_view.toPlainText() == (
        "我现在主要负责执行工具任务，例如计算、查看时间和列出能力。普通聊天请使用小雨聊天窗口。"
    )
    assert "provider free text" not in window.result_view.toPlainText()
