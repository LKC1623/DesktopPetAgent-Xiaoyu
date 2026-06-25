from __future__ import annotations

from collections.abc import Callable

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.contracts import AgentPlanner
from app.agent.models import AgentPlan, AgentRequest


class AgentPlannerRouter(AgentPlanner):
    def __init__(
        self,
        *,
        command_planner: AgentPlanner,
        natural_language_planner_factory: Callable[[], AgentPlanner],
        config: AgentPlannerConfig,
    ) -> None:
        self._command_planner = command_planner
        self._natural_language_planner_factory = natural_language_planner_factory
        self._config = config
        self._cached_natural_language_planner: AgentPlanner | None = None

    @property
    def config(self) -> AgentPlannerConfig:
        return self._config

    def is_async_planning_request(self, request: AgentRequest) -> bool:
        prompt = request.prompt.strip() if isinstance(request.prompt, str) else ""
        return bool(
            prompt
            and not prompt.startswith("/")
            and self._config.natural_language_enabled
            and self._config.provider == "deepseek"
        )

    def plan(self, request: AgentRequest) -> AgentPlan:
        prompt = request.prompt.strip() if isinstance(request.prompt, str) else ""
        clean_request = AgentRequest(
            prompt=prompt,
            request_id=request.request_id,
            metadata=request.metadata,
        )
        if prompt.startswith("/"):
            return self._command_planner.plan(clean_request)
        note_gate_error = self._note_gate_error(prompt)
        if note_gate_error:
            return AgentPlan(
                error_code=note_gate_error,
                safe_summary="Natural-language note planning is not enabled.",
            )
        if _looks_like_reminder_prompt(prompt):
            return AgentPlan(
                error_code="agent_reminder_natural_language_disabled",
                safe_summary="Natural-language reminder planning is not enabled.",
            )
        if _looks_like_task_prompt(prompt):
            return AgentPlan(
                error_code="agent_task_natural_language_disabled",
                safe_summary="Natural-language task planning is not enabled.",
            )
        if not self._config.natural_language_enabled:
            return AgentPlan(
                error_code="agent_natural_language_disabled",
                safe_summary=(
                    "Natural-language Agent planning is disabled. "
                    "Use slash commands such as /help, /time, or /calc."
                ),
            )
        if self._config.provider != "deepseek":
            return AgentPlan(
                error_code="agent_planner_provider_unsupported",
                safe_summary="Natural-language Agent planner provider is unsupported.",
            )
        return self._natural_language_planner().plan(clean_request)

    def _natural_language_planner(self) -> AgentPlanner:
        if self._cached_natural_language_planner is None:
            self._cached_natural_language_planner = self._natural_language_planner_factory()
        return self._cached_natural_language_planner

    def _note_gate_error(self, prompt: str) -> str:
        if not _looks_like_note_prompt(prompt):
            return ""
        if not self._config.natural_language_enabled or self._config.provider != "deepseek":
            return "agent_note_planning_disabled"
        if _looks_like_note_create_prompt(prompt) and not self._config.note_create_enabled:
            return "agent_note_create_planning_disabled"
        if _looks_like_note_read_prompt(prompt) and not self._config.note_read_tools_enabled:
            return "agent_note_planning_disabled"
        return ""


def _looks_like_note_prompt(prompt: str) -> bool:
    return _looks_like_note_create_prompt(prompt) or _looks_like_note_read_prompt(prompt)


def _looks_like_note_create_prompt(prompt: str) -> bool:
    lowered = prompt.strip().lower()
    return any(
        marker in lowered
        for marker in (
            "帮我记一下",
            "记录一下",
            "保存为笔记",
            "保存笔记",
            "create note",
            "save note",
        )
    )


def _looks_like_note_read_prompt(prompt: str) -> bool:
    lowered = prompt.strip().lower()
    return any(
        marker in lowered
        for marker in (
            "列出我的笔记",
            "列出笔记",
            "我的笔记",
            "读取笔记",
            "show note",
            "list notes",
        )
    )


def _looks_like_reminder_prompt(prompt: str) -> bool:
    lowered = prompt.strip().lower()
    return any(
        marker in lowered
        for marker in (
            "提醒我",
            "提醒一下",
            "remind me",
        )
    )


def _looks_like_task_prompt(prompt: str) -> bool:
    lowered = prompt.strip().lower()
    return any(
        marker in lowered
        for marker in (
            "待办",
            "任务",
            "todo",
            "task",
        )
    ) and any(
        marker in lowered
        for marker in (
            "添加",
            "创建",
            "新增",
            "完成",
            "add",
            "create",
            "complete",
            "done",
        )
    )
