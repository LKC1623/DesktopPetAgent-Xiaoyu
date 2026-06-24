from __future__ import annotations

from app.agent.contracts import AgentPlanner
from app.agent.models import AgentPlan, AgentRequest


class FakeAgentPlanner(AgentPlanner):
    def __init__(self, plan: AgentPlan):
        self.plan_result = plan
        self.requests: list[AgentRequest] = []

    def plan(self, request: AgentRequest) -> AgentPlan:
        self.requests.append(request)
        return self.plan_result
