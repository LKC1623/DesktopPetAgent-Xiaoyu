from __future__ import annotations

from app.agent import (
    AgentController,
    AgentPlan,
    AgentRequest,
    AgentTool,
    FakeAgentPlanner,
    ToolCall,
    ToolRegistry,
    ToolResult,
    ToolRisk,
)
from app.agent.command_planner import CommandAgentPlanner
from app.agent.tools.calculator import CalculatorTool
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


class SideEffectTool(AgentTool):
    name = "side"
    description = "Side effect."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    argument_schema = {"value": str}

    def __init__(self) -> None:
        self.calls: list[ToolCall] = []

    def execute(self, call: ToolCall) -> ToolResult:
        self.calls.append(call)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"approved {call.arguments['value']}",
        )


def make_calculator_ui(qapp):
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    agent_controller = AgentController(
        planner=CommandAgentPlanner(),
        registry=registry,
    )
    window = AgentWindow()
    ui_controller = AgentUiController(window=window, agent_controller=agent_controller)
    return window, ui_controller


def test_command_submission_runs_agent_and_renders_result(qapp):
    window, _ = make_calculator_ui(qapp)

    window.command_input.setText("/calc 2 + 3")
    window.submit_current_command()

    assert window.status_label.text() == "Completed"
    assert "5" in window.result_view.toPlainText()


def test_unknown_command_renders_safe_error_without_stack_trace(qapp):
    window, _ = make_calculator_ui(qapp)

    window.command_input.setText("hello")
    window.submit_current_command()

    assert window.status_label.text() == "Error"
    assert "must start with '/'" in window.result_view.toPlainText()
    assert "Traceback" not in window.result_view.toPlainText()


def test_cancel_button_calls_agent_controller_cancel(qapp):
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = ToolCall(
        call_id="side-1",
        tool_name="side",
        arguments={"value": "x"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )
    agent_controller = AgentController(
        planner=FakeAgentPlanner(AgentPlan(tool_calls=[call])),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=agent_controller)

    window.command_input.setText("/side")
    window.submit_current_command()
    window.cancel_button.click()

    assert window.status_label.text() == "Cancelled"
    assert tool.calls == []
    assert agent_controller.confirm("side-1").error_code == "agent_no_pending_confirmation"


def test_confirmation_accept_executes_exact_pending_call(qapp):
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = ToolCall(
        call_id="side-1",
        tool_name="side",
        arguments={"value": "x"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )
    agent_controller = AgentController(
        planner=FakeAgentPlanner(AgentPlan(tool_calls=[call])),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=agent_controller)

    window.command_input.setText("/side")
    window.submit_current_command()

    assert window.pending_confirmation_call_id == "side-1"
    window.confirm_button.click()

    assert [stored.call_id for stored in tool.calls] == ["side-1"]
    assert window.status_label.text() == "Completed"
    assert "approved x" in window.result_view.toPlainText()


def test_confirmation_reject_does_not_execute(qapp):
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = ToolCall(
        call_id="side-1",
        tool_name="side",
        arguments={"value": "x"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )
    agent_controller = AgentController(
        planner=FakeAgentPlanner(AgentPlan(tool_calls=[call])),
        registry=registry,
    )
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=agent_controller)

    window.command_input.setText("/side")
    window.submit_current_command()
    window.reject_button.click()

    assert tool.calls == []
    assert window.status_label.text() == "Cancelled"


def test_window_cancel_ignores_late_result_signal(qapp):
    window, ui_controller = make_calculator_ui(qapp)

    window.set_running(True)
    window.cancel_button.click()
    ui_controller.agent_controller.result_ready.emit(
        ToolResult(
            call_id="late",
            success=True,
            safe_summary="late result",
        )
    )

    assert window.status_label.text() == "Cancelled"
    assert "late result" not in window.result_view.toPlainText()


def test_ui_controller_builds_agent_request_from_command_only(qapp):
    captured: list[AgentRequest] = []

    class RecordingPlanner(CommandAgentPlanner):
        def plan(self, request: AgentRequest) -> AgentPlan:
            captured.append(request)
            return AgentPlan(error_code="agent_command_empty", safe_summary="stop")

    registry = ToolRegistry()
    agent_controller = AgentController(planner=RecordingPlanner(), registry=registry)
    window = AgentWindow()
    AgentUiController(window=window, agent_controller=agent_controller)

    window.command_input.setText("/time")
    window.submit_current_command()

    assert [request.prompt for request in captured] == ["/time"]
