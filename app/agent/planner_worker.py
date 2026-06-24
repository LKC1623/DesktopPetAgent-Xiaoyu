from __future__ import annotations

import time

from PySide6.QtCore import QObject, QRunnable, Signal

from app.agent.contracts import AgentPlanner
from app.agent.models import AgentPlan, AgentRequest


class AgentPlannerSignals(QObject):
    completed = Signal(str, object)


class AgentPlannerTask(QRunnable):
    def __init__(
        self,
        *,
        request_id: str,
        request: AgentRequest,
        planner: AgentPlanner,
        timeout_seconds: float,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.request = request
        self.planner = planner
        self.timeout_seconds = timeout_seconds
        self.signals = AgentPlannerSignals()

    def run(self) -> None:
        started_at = time.monotonic()
        try:
            plan = self.planner.plan(self.request)
        except Exception:
            plan = AgentPlan(
                error_code="agent_planner_failed",
                safe_summary="Agent planner failed safely.",
            )
        elapsed = time.monotonic() - started_at
        if elapsed > self.timeout_seconds:
            plan = AgentPlan(
                error_code="agent_planner_timeout",
                safe_summary="Agent planner timed out safely.",
            )
        self.signals.completed.emit(self.request_id, plan)
