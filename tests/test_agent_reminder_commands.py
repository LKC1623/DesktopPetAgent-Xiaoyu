from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentRequest
from app.agent.planner_router import AgentPlannerRouter
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.state import ToolRisk
from app.agent.ui_controller import build_default_agent_ui_controller


def plan_for(command: str):
    return CommandAgentPlanner().plan(AgentRequest(prompt=command))


def test_remind_command_creates_confirmed_local_side_effect_call():
    plan = plan_for("/remind 10m 休息一下")

    assert plan.error_code == ""
    call = plan.tool_calls[0]
    assert call.tool_name == "create_reminder"
    assert call.arguments == {
        "duration_text": "10m",
        "delay_seconds": 600,
        "message": "休息一下",
    }
    assert call.risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert call.user_confirmation_required is True


def test_remind_rejects_chained_slash_command_without_confirmation():
    plan = plan_for("/remind 10m 休息 /reminders")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_chained_not_supported"


def test_reminders_command_lists_reminders():
    plan = plan_for("/reminders")

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "list_reminders"
    assert plan.tool_calls[0].risk is ToolRisk.READ_ONLY


def test_remind_cancel_command_requires_confirmation():
    reminder_id = "22222222-2222-4222-8222-222222222222"
    plan = plan_for(f"/remind cancel {reminder_id}")

    assert plan.error_code == ""
    call = plan.tool_calls[0]
    assert call.tool_name == "cancel_reminder"
    assert call.arguments == {"reminder_id": reminder_id}
    assert call.risk is ToolRisk.LOCAL_SIDE_EFFECT


def test_remind_help_is_offline_and_read_only():
    plan = plan_for("/remind help")

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "reminder_help"


def test_invalid_duration_inputs_are_rejected():
    assert plan_for("/remind soon 休息").error_code == "agent_reminder_duration_invalid"
    assert plan_for("/remind 9s 太短").error_code == "agent_reminder_duration_too_short"
    assert plan_for("/remind 366d 太长").error_code == "agent_reminder_duration_too_long"
    assert plan_for("/remind 10m   ").error_code == "agent_reminder_message_empty"
    assert plan_for("/remind 0m 休息").error_code == "agent_reminder_duration_invalid"


def test_reminder_slash_commands_do_not_create_deepseek_client():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    for command in [
        "/remind 10m 休息一下",
        "/reminders",
        "/remind cancel 22222222-2222-4222-8222-222222222222",
    ]:
        plan = router.plan(AgentRequest(prompt=command))
        assert plan.error_code == ""

    assert created == []


def test_natural_language_reminder_returns_disabled_error_without_deepseek():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="提醒我十分钟后休息"))

    assert plan.error_code == "agent_reminder_natural_language_disabled"
    assert created == []


def test_default_agent_ui_controller_uses_injected_reminder_store(qapp, tmp_path):
    store = JsonAgentReminderStore(tmp_path / "agent-reminders")
    ui = build_default_agent_ui_controller(reminder_store=store)

    ui.submit_command("/remind 10m 测试提醒")
    ui.confirm("command-1")

    assert store.list_summaries()[0].message == "测试提醒"
