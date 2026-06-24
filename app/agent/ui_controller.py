from __future__ import annotations

from PySide6.QtCore import QObject

from app.agent.command_planner import CommandAgentPlanner
from app.agent.controller import AgentController
from app.agent.models import AgentRequest, AgentRunResult, ToolCall
from app.agent.registry import ToolRegistry
from app.agent.state import AgentState
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.window import AgentWindow


class AgentUiController(QObject):
    def __init__(
        self,
        *,
        window: AgentWindow,
        agent_controller: AgentController,
    ) -> None:
        super().__init__(window)
        self.window = window
        self.agent_controller = agent_controller
        self._accept_results = True
        self.window.agent_ui_controller = self

        self.window.command_submitted.connect(self.submit_command)
        self.window.cancel_requested.connect(self.cancel)
        self.window.confirmation_accepted.connect(self.confirm)
        self.window.confirmation_rejected.connect(self.reject)
        self.agent_controller.state_changed.connect(self._on_state_changed)
        self.agent_controller.confirmation_required.connect(self._on_confirmation_required)

    def show_window(self) -> None:
        self.window.show_and_focus()

    def submit_command(self, command: str) -> AgentRunResult:
        self._accept_results = True
        self.window.set_running(True)
        result = self.agent_controller.run(AgentRequest(prompt=command))
        if result.error_code == "agent_confirmation_required":
            return result
        self._render_result(result)
        return result

    def cancel(self) -> AgentRunResult:
        self._accept_results = False
        result = self.agent_controller.cancel()
        self.window.show_cancelled(result.safe_summary)
        return result

    def confirm(self, call_id: str) -> AgentRunResult:
        self._accept_results = True
        result = self.agent_controller.confirm(call_id)
        self._render_result(result)
        return result

    def reject(self, call_id: str) -> AgentRunResult:
        self._accept_results = False
        result = self.agent_controller.reject(call_id)
        self.window.show_cancelled(result.safe_summary)
        return result

    def _on_state_changed(self, state: AgentState) -> None:
        if state is AgentState.PLANNING:
            self.window.set_status("Planning")
        elif state is AgentState.EXECUTING:
            self.window.set_status("Executing")
        elif state is AgentState.AWAITING_CONFIRMATION:
            self.window.set_status("Awaiting confirmation")

    def _on_confirmation_required(self, call: ToolCall) -> None:
        summary = f"Run {call.tool_name} with explicit one-time approval."
        self.window.show_confirmation(call.call_id, call.tool_name, summary)

    def _render_result(self, result: AgentRunResult) -> None:
        if not self._accept_results:
            return
        summary = self._format_result_summary(result)
        if result.success:
            self.window.show_result(summary)
        elif result.error_code == "agent_confirmation_rejected":
            self.window.show_cancelled(summary)
        else:
            self.window.show_error(summary)

    def _format_result_summary(self, result: AgentRunResult) -> str:
        if result.results:
            return "\n".join(tool_result.safe_summary for tool_result in result.results)
        return result.safe_summary


def build_default_agent_ui_controller() -> AgentUiController:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    agent_controller = AgentController(
        planner=CommandAgentPlanner(),
        registry=registry,
    )
    return AgentUiController(
        window=AgentWindow(),
        agent_controller=agent_controller,
    )
