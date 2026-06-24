from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from app.agent.contracts import AgentPlanner
from app.agent.models import (
    AgentPlan,
    AgentRequest,
    AgentRunResult,
    ToolCall,
    ToolResult,
)
from app.agent.registry import ToolRegistry
from app.agent.state import AgentState, ToolRisk


class AgentController(QObject):
    state_changed = Signal(object)
    confirmation_required = Signal(object)
    result_ready = Signal(object)

    def __init__(
        self,
        *,
        planner: AgentPlanner,
        registry: ToolRegistry,
        max_tool_calls: int = 3,
    ) -> None:
        super().__init__()
        self._planner = planner
        self._registry = registry
        self._max_tool_calls = max_tool_calls
        self._state = AgentState.IDLE
        self._pending_call: ToolCall | None = None
        self._cancelled = False

    @property
    def state(self) -> AgentState:
        return self._state

    @property
    def has_pending_confirmation(self) -> bool:
        return self._pending_call is not None

    def run(self, request: AgentRequest) -> AgentRunResult:
        if self._pending_call is not None:
            return self._error_result(
                "agent_run_in_progress",
                "An Agent run is already awaiting confirmation.",
            )
        if self._state not in {AgentState.IDLE, AgentState.COMPLETED, AgentState.ERROR, AgentState.CANCELLED}:
            return self._error_result(
                "agent_run_in_progress",
                "An Agent run is already active.",
            )

        self._cancelled = False
        self._set_state(AgentState.PLANNING)
        try:
            plan = self._planner.plan(request)
        except Exception:
            self._set_state(AgentState.ERROR)
            result = self._error_result("agent_planning_failed", "Planning failed safely.")
            self._reset_to_idle()
            return result

        validation_error = self._validate_plan(plan)
        if validation_error is not None:
            self._set_state(AgentState.ERROR)
            self.result_ready.emit(validation_error)
            self._reset_to_idle()
            return validation_error

        return self._execute_plan(plan)

    def run_plan(self, plan: AgentPlan) -> AgentRunResult:
        if self._pending_call is not None:
            return self._error_result(
                "agent_run_in_progress",
                "An Agent run is already awaiting confirmation.",
            )
        if self._state not in {AgentState.IDLE, AgentState.COMPLETED, AgentState.ERROR, AgentState.CANCELLED}:
            return self._error_result(
                "agent_run_in_progress",
                "An Agent run is already active.",
            )
        self._cancelled = False
        validation_error = self._validate_plan(plan)
        if validation_error is not None:
            self._set_state(AgentState.ERROR)
            self.result_ready.emit(validation_error)
            self._reset_to_idle()
            return validation_error
        return self._execute_plan(plan)

    def confirm(self, call_id: str) -> AgentRunResult:
        if self._pending_call is None:
            return self._error_result(
                "agent_confirmation_invalid",
                "Agent confirmation is no longer valid.",
            )
        if self._pending_call.call_id != call_id:
            return self._error_result(
                "agent_confirmation_invalid",
                "Agent confirmation is no longer valid.",
            )
        call = self._pending_call
        self._pending_call = None
        self._set_state(AgentState.EXECUTING)
        result = self._registry.execute(call, confirmed=True)
        return self._finish_from_tool_result(result)

    def reject(self, call_id: str) -> AgentRunResult:
        if self._pending_call is None:
            return self._error_result(
                "agent_confirmation_invalid",
                "Agent confirmation is no longer valid.",
            )
        if self._pending_call.call_id != call_id:
            return self._error_result(
                "agent_confirmation_invalid",
                "Agent confirmation is no longer valid.",
            )
        self._pending_call = None
        self._set_state(AgentState.CANCELLED)
        result = self._error_result(
            "agent_confirmation_rejected",
            "Agent tool call was rejected.",
        )
        self._reset_to_idle()
        return result

    def cancel(self) -> AgentRunResult:
        self._cancelled = True
        self._pending_call = None
        self._set_state(AgentState.CANCELLED)
        result = self._error_result("agent_cancelled", "Agent run was cancelled.")
        self._reset_to_idle()
        return result

    def _validate_plan(self, plan: AgentPlan) -> AgentRunResult | None:
        if plan.error_code:
            return self._error_result(
                plan.error_code,
                plan.safe_summary or "Agent command could not be planned safely.",
            )
        if len(plan.tool_calls) > self._max_tool_calls:
            return self._error_result(
                "agent_tool_call_budget_exceeded",
                "Agent plan exceeded the tool call budget.",
            )
        return None

    def _execute_plan(self, plan: AgentPlan) -> AgentRunResult:
        results: list[ToolResult] = []
        for call in plan.tool_calls:
            if self._cancelled:
                return self._error_result("agent_cancelled", "Agent run was cancelled.")
            tool = self._registry.get(call.tool_name)
            if tool is None:
                return self._finish_from_tool_result(
                    ToolResult(
                        call_id=call.call_id,
                        success=False,
                        safe_summary=f"Tool not found: {call.tool_name}",
                        error_code="agent_tool_not_found",
                    )
                )
            argument_error = tool.validate_arguments(call.arguments)
            if argument_error:
                return self._finish_from_tool_result(
                    ToolResult(
                        call_id=call.call_id,
                        success=False,
                        safe_summary="Tool arguments are invalid.",
                        error_code=argument_error,
                    )
                )
            if tool.risk is not ToolRisk.READ_ONLY:
                self._pending_call = call
                self._set_state(AgentState.AWAITING_CONFIRMATION)
                self.confirmation_required.emit(call)
                return AgentRunResult(
                    success=False,
                    safe_summary="Agent tool call requires confirmation.",
                    error_code="agent_confirmation_required",
                )
            self._set_state(AgentState.EXECUTING)
            result = self._registry.execute(call)
            results.append(result)
            if not result.success:
                return self._finish_from_tool_result(result)
        self._set_state(AgentState.COMPLETED)
        run_result = AgentRunResult(
            success=True,
            safe_summary="Agent run completed.",
            results=results,
        )
        self.result_ready.emit(run_result)
        self._reset_to_idle()
        return run_result

    def _finish_from_tool_result(self, result: ToolResult) -> AgentRunResult:
        if result.success:
            self._set_state(AgentState.COMPLETED)
            run_result = AgentRunResult(
                success=True,
                safe_summary=result.safe_summary,
                results=[result],
            )
        else:
            self._set_state(AgentState.ERROR)
            run_result = AgentRunResult(
                success=False,
                safe_summary=result.safe_summary,
                results=[result],
                error_code=result.error_code,
            )
        self.result_ready.emit(run_result)
        self._reset_to_idle()
        return run_result

    def _error_result(self, error_code: str, safe_summary: str) -> AgentRunResult:
        return AgentRunResult(
            success=False,
            safe_summary=safe_summary,
            error_code=error_code,
        )

    def _set_state(self, state: AgentState) -> None:
        if self._state is state:
            return
        self._state = state
        self.state_changed.emit(state)

    def _reset_to_idle(self) -> None:
        self._set_state(AgentState.IDLE)
