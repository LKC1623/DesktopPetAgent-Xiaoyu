from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentPlan, AgentPlanner, AgentRequest, ToolCall, ToolRisk
from app.agent.planner_router import AgentPlannerRouter


class RecordingPlanner(AgentPlanner):
    def __init__(self, plan: AgentPlan):
        self.plan_result = plan
        self.requests: list[AgentRequest] = []

    def plan(self, request: AgentRequest) -> AgentPlan:
        self.requests.append(request)
        return self.plan_result


def make_plan(tool_name: str) -> AgentPlan:
    return AgentPlan(
        tool_calls=[
            ToolCall(
                call_id="call-1",
                tool_name=tool_name,
                arguments={},
                risk=ToolRisk.READ_ONLY,
                user_confirmation_required=False,
            )
        ]
    )


def test_slash_command_uses_command_planner_and_does_not_create_deepseek():
    command_planner = RecordingPlanner(make_plan("current_time"))
    created = []

    router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="  /time "))

    assert plan.tool_calls[0].tool_name == "current_time"
    assert len(command_planner.requests) == 1
    assert created == []


def test_time_slash_command_stays_offline_when_natural_language_enabled():
    command_planner = RecordingPlanner(make_plan("current_time"))
    created = []
    router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    router.plan(AgentRequest(prompt="/time"))

    assert created == []


def test_status_slash_command_stays_offline_when_natural_language_enabled():
    command_planner = RecordingPlanner(make_plan("agent_status"))
    created = []
    router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="/status"))

    assert plan.tool_calls[0].tool_name == "agent_status"
    assert created == []


def test_natural_language_disabled_returns_safe_error():
    command_planner = RecordingPlanner(make_plan("current_time"))
    router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=lambda: RecordingPlanner(make_plan("calculator")),
        config=AgentPlannerConfig(natural_language_enabled=False, provider="command"),
    )

    plan = router.plan(AgentRequest(prompt="现在几点？"))

    assert plan.error_code == "agent_natural_language_disabled"
    assert command_planner.requests == []


def test_enabled_natural_language_uses_deepseek_planner_once():
    command_planner = RecordingPlanner(make_plan("current_time"))
    natural_planner = RecordingPlanner(make_plan("calculator"))
    created = []

    def factory():
        created.append(True)
        return natural_planner

    router = AgentPlannerRouter(
        command_planner=command_planner,
        natural_language_planner_factory=factory,
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="帮我算 1+1"))

    assert plan.tool_calls[0].tool_name == "calculator"
    assert command_planner.requests == []
    assert [request.prompt for request in natural_planner.requests] == ["帮我算 1+1"]
    assert created == [True]


def test_unsupported_provider_is_rejected_without_deepseek_creation():
    created = []
    router = AgentPlannerRouter(
        command_planner=RecordingPlanner(make_plan("current_time")),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="other"),
    )

    plan = router.plan(AgentRequest(prompt="现在几点？"))

    assert plan.error_code == "agent_planner_provider_unsupported"
    assert created == []
