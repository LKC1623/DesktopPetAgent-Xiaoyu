from __future__ import annotations

from app.agent import ToolRisk
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentRequest


def plan_for(command: str):
    return CommandAgentPlanner().plan(AgentRequest(prompt=command))


def test_calc_command_creates_calculator_tool_call():
    plan = plan_for("/calc 12 * (3 + 4)")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    call = plan.tool_calls[0]
    assert call.tool_name == "calculator"
    assert call.arguments == {"expression": "12 * (3 + 4)"}
    assert call.risk is ToolRisk.READ_ONLY
    assert call.user_confirmation_required is False


def test_time_command_creates_current_time_tool_call():
    plan = plan_for("/time")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].tool_name == "current_time"
    assert plan.tool_calls[0].arguments == {}


def test_tools_command_creates_capabilities_tool_call():
    plan = plan_for("/tools")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].tool_name == "list_capabilities"


def test_status_command_creates_read_only_status_tool_call():
    plan = plan_for("/status")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].tool_name == "agent_status"
    assert plan.tool_calls[0].risk is ToolRisk.READ_ONLY
    assert plan.tool_calls[0].user_confirmation_required is False


def test_help_command_maps_to_capabilities_tool_call():
    plan = plan_for("/help")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    assert plan.tool_calls[0].tool_name == "list_capabilities"


def test_empty_command_returns_safe_error():
    plan = plan_for("   ")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_empty"
    assert "empty" in plan.safe_summary.lower()


def test_unknown_slash_command_returns_safe_error():
    plan = plan_for("/dance")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_unknown"


def test_natural_language_is_not_guessed_as_tool_call():
    plan = plan_for("what time is it?")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_unknown"


def test_one_command_generates_at_most_one_tool_call():
    plan = plan_for("/calc 1 + 2 /time")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_chained_not_supported"


def test_chained_slash_command_guard_does_not_reject_plain_text():
    plan = plan_for("/calc 1 + 2")

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "calculator"


def test_overlong_command_is_rejected():
    planner = CommandAgentPlanner(max_command_length=10)

    plan = planner.plan(AgentRequest(prompt="/calc " + "1" * 20))

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_too_long"


def test_planner_does_not_execute_tools():
    planner = CommandAgentPlanner()

    plan = planner.plan(AgentRequest(prompt="/calc 1 / 0"))

    assert plan.error_code == ""
    assert plan.tool_calls[0].arguments == {"expression": "1 / 0"}
