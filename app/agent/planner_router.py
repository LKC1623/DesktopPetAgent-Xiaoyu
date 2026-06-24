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
