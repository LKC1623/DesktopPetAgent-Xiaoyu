from __future__ import annotations

import uuid
from collections.abc import Callable

from PySide6.QtCore import QObject, QThreadPool

from ai.agent_planner_config import AgentPlannerConfig
from ai.llm_config import LLMConfig, DEFAULT_DEEPSEEK_BASE_URL
from app.agent.command_planner import CommandAgentPlanner
from app.agent.controller import AgentController
from app.agent.deepseek_planner import DeepSeekAgentPlanner, DeepSeekToolPlanningClient
from app.agent.localization import (
    format_tool_confirmation,
    format_agent_help,
    format_agent_result_error,
    format_tool_result,
    localize_agent_state,
    localize_tool_name,
)
from app.agent.models import AgentPlan, AgentRequest, AgentRunResult, ToolCall
from app.agent.notes.store import AgentNoteStore, JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.planner_router import AgentPlannerRouter
from app.agent.planner_worker import AgentPlannerTask
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import AgentReminderStore, JsonAgentReminderStore
from app.agent.reminders.tools import (
    CancelReminderTool,
    CreateReminderTool as CreateReminderToolForReminders,
    ListRemindersTool,
    ReminderHelpTool,
)
from app.agent.state import AgentState
from app.agent.tasks.store import AgentTaskStore, JsonAgentTaskStore
from app.agent.tasks.tools import (
    CompleteTaskTool,
    CreateTaskTool,
    ListTasksTool,
    ReadTaskTool,
    TaskHelpTool,
)
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.tools.status import AgentStatusTool
from app.agent.tools.today import TodayOverviewTool
from app.agent.window import AgentWindow


class AgentUiController(QObject):
    def __init__(
        self,
        *,
        window: AgentWindow,
        agent_controller: AgentController,
        planner_router: AgentPlannerRouter | None = None,
        thread_pool: QThreadPool | None = None,
        planner_task_runner: Callable[[AgentPlannerTask], None] | None = None,
    ) -> None:
        super().__init__(window)
        self.window = window
        self.agent_controller = agent_controller
        self.planner_router = planner_router
        self.thread_pool = thread_pool or QThreadPool.globalInstance()
        self._planner_task_runner = planner_task_runner or self.thread_pool.start
        self._accept_results = True
        self._active_planning_request_id = ""
        self._active_planner_tasks: dict[str, AgentPlannerTask] = {}
        self.window.agent_ui_controller = self

        self.window.command_submitted.connect(self.submit_command)
        self.window.cancel_requested.connect(self.cancel)
        self.window.closed.connect(self._on_window_closed)
        self.window.confirmation_accepted.connect(self.confirm)
        self.window.confirmation_rejected.connect(self.reject)
        self.agent_controller.state_changed.connect(self._on_state_changed)
        self.agent_controller.confirmation_required.connect(self._on_confirmation_required)

    def show_window(self) -> None:
        self.window.show_and_focus()

    def submit_command(self, command: str) -> AgentRunResult:
        if self._active_planning_request_id:
            return AgentRunResult(
                success=False,
                safe_summary="An Agent run is already active.",
                error_code="agent_run_in_progress",
            )
        self._accept_results = True
        request_id = uuid.uuid4().hex
        request = AgentRequest(prompt=command, request_id=request_id)
        if command.strip().lower() == "/help":
            self.window.show_result(format_agent_help())
            return AgentRunResult(success=True, safe_summary=format_agent_help())
        if self.planner_router is not None:
            if self.planner_router.is_async_planning_request(request):
                return self._start_async_planning(request)
            self.window.set_running(True)
            result = self.agent_controller.run_plan(
                self.planner_router.plan(request)
            )
            if result.error_code == "agent_confirmation_required":
                return result
            self._render_result(result)
            return result
        self.window.set_running(True)
        result = self.agent_controller.run(request)
        if result.error_code == "agent_confirmation_required":
            return result
        self._render_result(result)
        return result

    def cancel(self) -> AgentRunResult:
        self._accept_results = False
        self._active_planning_request_id = ""
        self._active_planner_tasks.clear()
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
            self.window.set_status(localize_agent_state(state))
        elif state is AgentState.EXECUTING:
            self.window.set_status(localize_agent_state(state))
        elif state is AgentState.AWAITING_CONFIRMATION:
            self.window.set_status(localize_agent_state(state))

    def _on_confirmation_required(self, call: ToolCall) -> None:
        self.window.show_confirmation(
            call.call_id,
            localize_tool_name(call.tool_name),
            format_tool_confirmation(call),
        )

    def _start_async_planning(self, request: AgentRequest) -> AgentRunResult:
        self._active_planning_request_id = request.request_id
        self.window.set_running(True)
        self.window.set_status(localize_agent_state(AgentState.PLANNING))
        task = AgentPlannerTask(
            request_id=request.request_id,
            request=request,
            planner=self.planner_router,
            timeout_seconds=self.planner_router.config.timeout_seconds,
        )
        self._active_planner_tasks[request.request_id] = task
        task.signals.completed.connect(self._on_planner_completed)
        self._planner_task_runner(task)
        return AgentRunResult(
            success=False,
            safe_summary="Agent planner started.",
            error_code="agent_planning_started",
        )

    def _on_planner_completed(self, request_id: str, plan: object) -> None:
        self._active_planner_tasks.pop(request_id, None)
        if request_id != self._active_planning_request_id:
            return
        self._active_planning_request_id = ""
        if not self._accept_results:
            return
        if not isinstance(plan, AgentPlan):
            return
        result = self.agent_controller.run_plan(plan)
        if result.error_code == "agent_confirmation_required":
            return
        self._render_result(result)

    def _on_window_closed(self) -> None:
        if self._active_planning_request_id or self.agent_controller.has_pending_confirmation:
            self.cancel()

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
            return "\n".join(format_tool_result(tool_result) for tool_result in result.results)
        if result.error_code:
            return format_agent_result_error(result.error_code)
        return result.safe_summary


def build_default_agent_ui_controller(
    *,
    agent_planner_config: AgentPlannerConfig | None = None,
    llm_config: LLMConfig | None = None,
    note_store: AgentNoteStore | None = None,
    reminder_store: AgentReminderStore | None = None,
    task_store: AgentTaskStore | None = None,
) -> AgentUiController:
    registry = ToolRegistry()
    active_note_store = note_store or JsonAgentNoteStore()
    active_reminder_store = reminder_store or JsonAgentReminderStore()
    active_task_store = task_store or JsonAgentTaskStore()
    planner_config = agent_planner_config or AgentPlannerConfig()
    active_llm_config = llm_config or LLMConfig()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    registry.register(CreateNoteTool(active_note_store))
    registry.register(ListNotesTool(active_note_store))
    registry.register(ReadNoteTool(active_note_store))
    registry.register(CreateReminderToolForReminders(active_reminder_store))
    registry.register(ListRemindersTool(active_reminder_store))
    registry.register(CancelReminderTool(active_reminder_store))
    registry.register(ReminderHelpTool())
    registry.register(CreateTaskTool(active_task_store))
    registry.register(ListTasksTool(active_task_store))
    registry.register(ReadTaskTool(active_task_store))
    registry.register(CompleteTaskTool(active_task_store))
    registry.register(TaskHelpTool())
    registry.register(
        TodayOverviewTool(
            task_store=active_task_store,
            reminder_store=active_reminder_store,
            note_store=active_note_store,
        )
    )
    registry.register(
        AgentStatusTool(
            registry=registry,
            note_store=active_note_store,
            reminder_store=active_reminder_store,
            task_store=active_task_store,
            planner_config=planner_config,
            api_key_configured=bool(active_llm_config.deepseek_api_key.strip()),
        )
    )
    command_planner = CommandAgentPlanner()

    def natural_language_planner_factory() -> DeepSeekAgentPlanner:
        model = planner_config.model or active_llm_config.deepseek_model
        return DeepSeekAgentPlanner(
            client=DeepSeekToolPlanningClient(
                api_key=active_llm_config.deepseek_api_key,
                base_url=active_llm_config.deepseek_base_url or DEFAULT_DEEPSEEK_BASE_URL,
            ),
            registry=registry,
            model=model,
            timeout_seconds=planner_config.timeout_seconds,
            max_tool_calls=planner_config.max_tool_calls,
            tool_exposure_config=planner_config,
        )

    planner_router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=natural_language_planner_factory,
        config=planner_config,
    )
    agent_controller = AgentController(
        planner=command_planner,
        registry=registry,
    )
    return AgentUiController(
        window=AgentWindow(),
        agent_controller=agent_controller,
        planner_router=planner_router,
    )
