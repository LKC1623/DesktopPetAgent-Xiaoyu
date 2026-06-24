from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentController, AgentPlan, AgentPlanner, AgentRequest, ToolCall, ToolRegistry, ToolRisk
from app.agent.command_planner import CommandAgentPlanner
from app.agent.planner_router import AgentPlannerRouter
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


class RecordingPlanner(AgentPlanner):
    def __init__(self, plan: AgentPlan):
        self.plan_result = plan
        self.requests: list[AgentRequest] = []

    def plan(self, request: AgentRequest) -> AgentPlan:
        self.requests.append(request)
        return self.plan_result


def make_current_time_plan() -> AgentPlan:
    return AgentPlan(
        tool_calls=[
            ToolCall(
                call_id="planner-1",
                tool_name="current_time",
                arguments={},
                risk=ToolRisk.READ_ONLY,
                user_confirmation_required=False,
            )
        ]
    )


def make_ui(*, router: AgentPlannerRouter, task_runner=None):
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    controller = AgentController(planner=CommandAgentPlanner(), registry=registry)
    window = AgentWindow()
    ui = AgentUiController(
        window=window,
        agent_controller=controller,
        planner_router=router,
        planner_task_runner=task_runner,
    )
    return window, ui


def test_disabled_natural_language_returns_error_without_creating_deepseek(qapp):
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=False, provider="command"),
    )
    window, _ = make_ui(router=router)

    window.command_input.setText("现在几点？")
    window.submit_current_command()

    assert created == []
    assert window.status_label.text() == "Error"
    assert "disabled" in window.result_view.toPlainText()


def test_enabled_natural_language_uses_background_planner_task(qapp):
    tasks = []
    natural_planner = RecordingPlanner(make_current_time_plan())
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: natural_planner,
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )
    window, _ = make_ui(router=router, task_runner=tasks.append)

    window.command_input.setText("现在几点？")
    result = window.agent_ui_controller.submit_command("现在几点？")

    assert result.error_code == "agent_planning_started"
    assert window.status_label.text() == "Planning"
    assert len(tasks) == 1
    assert natural_planner.requests == []

    task = tasks[0]
    task.signals.completed.emit(task.request_id, make_current_time_plan())

    assert window.status_label.text() == "Completed"
    assert "Current local time:" in window.result_view.toPlainText()


def test_slash_command_remains_synchronous_and_offline(qapp):
    tasks = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: RecordingPlanner(make_current_time_plan()),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )
    window, _ = make_ui(router=router, task_runner=tasks.append)

    window.command_input.setText("/calc 2 + 4")
    window.submit_current_command()

    assert tasks == []
    assert window.status_label.text() == "Completed"
    assert window.result_view.toPlainText() == "6"


def test_cancel_ignores_late_planner_result(qapp):
    tasks = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: RecordingPlanner(make_current_time_plan()),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )
    window, _ = make_ui(router=router, task_runner=tasks.append)

    window.command_input.setText("现在几点？")
    window.submit_current_command()
    task = tasks[0]
    window.cancel_button.click()
    task.signals.completed.emit(task.request_id, make_current_time_plan())

    assert window.status_label.text() == "Cancelled"
    assert "Current local time:" not in window.result_view.toPlainText()


def test_close_window_ignores_late_planner_result(qapp):
    tasks = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: RecordingPlanner(make_current_time_plan()),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )
    window, _ = make_ui(router=router, task_runner=tasks.append)

    window.command_input.setText("现在几点？")
    window.submit_current_command()
    task = tasks[0]
    window.close()
    task.signals.completed.emit(task.request_id, make_current_time_plan())

    assert "Current local time:" not in window.result_view.toPlainText()


def test_second_active_natural_language_request_is_rejected(qapp):
    tasks = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: RecordingPlanner(make_current_time_plan()),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )
    window, ui = make_ui(router=router, task_runner=tasks.append)

    first = ui.submit_command("现在几点？")
    second = ui.submit_command("再问一次")

    assert first.error_code == "agent_planning_started"
    assert second.error_code == "agent_run_in_progress"
    assert len(tasks) == 1
