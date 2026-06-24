from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentPlan, AgentPlanner, AgentRequest, ToolCall, ToolRisk
from app.agent.command_planner import CommandAgentPlanner
from app.agent.planner_router import AgentPlannerRouter


class RecordingPlanner(AgentPlanner):
    def __init__(self) -> None:
        self.requests: list[AgentRequest] = []

    def plan(self, request: AgentRequest) -> AgentPlan:
        self.requests.append(request)
        return AgentPlan(
            [
                ToolCall(
                    "deepseek-1",
                    "create_note",
                    {"content": "x"},
                    ToolRisk.LOCAL_SIDE_EFFECT,
                    True,
                )
            ]
        )


def test_slash_note_commands_remain_offline_when_natural_language_enabled():
    natural_planner = RecordingPlanner()
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: natural_planner,
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            note_read_tools_enabled=True,
            note_create_enabled=True,
        ),
    )

    for command in [
        "/note add 离线保存",
        "/notes",
        "/note show 550e8400-e29b-41d4-a716-446655440000",
    ]:
        plan = router.plan(AgentRequest(prompt=command))
        assert plan.error_code == ""

    assert natural_planner.requests == []


def test_note_intents_return_specific_disabled_errors_before_deepseek_creation():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=False, provider="command"),
    )
    create_plan = router.plan(AgentRequest(prompt="帮我记一下明天下午复习数学"))
    list_plan = router.plan(AgentRequest(prompt="列出我的笔记"))

    assert create_plan.error_code == "agent_note_planning_disabled"
    assert list_plan.error_code == "agent_note_planning_disabled"
    assert created == []


def test_create_intent_requires_explicit_create_gate_even_when_deepseek_enabled():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            note_read_tools_enabled=True,
            note_create_enabled=False,
        ),
    )

    plan = router.plan(AgentRequest(prompt="保存为笔记：明天复习"))

    assert plan.error_code == "agent_note_create_planning_disabled"
    assert created == []


def test_read_intent_requires_note_read_gate_even_when_deepseek_enabled():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            note_read_tools_enabled=False,
            note_create_enabled=True,
        ),
    )

    plan = router.plan(AgentRequest(prompt="读取笔记 550e8400-e29b-41d4-a716-446655440000"))

    assert plan.error_code == "agent_note_planning_disabled"
    assert created == []
