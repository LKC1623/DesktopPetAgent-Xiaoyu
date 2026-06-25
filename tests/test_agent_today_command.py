from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentRequest
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.planner_router import AgentPlannerRouter
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.state import ToolRisk
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.ui_controller import build_default_agent_ui_controller


def plan_for(command: str):
    return CommandAgentPlanner().plan(AgentRequest(prompt=command))


def test_today_command_creates_read_only_today_overview_call():
    plan = plan_for("/today")

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    call = plan.tool_calls[0]
    assert call.tool_name == "today_overview"
    assert call.arguments == {}
    assert call.risk is ToolRisk.READ_ONLY
    assert call.user_confirmation_required is False


def test_today_slash_command_does_not_create_deepseek_client():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="/today"))

    assert plan.error_code == ""
    assert plan.tool_calls[0].tool_name == "today_overview"
    assert created == []


def test_default_agent_ui_controller_runs_today_overview(qapp, tmp_path):
    ui = build_default_agent_ui_controller(
        note_store=JsonAgentNoteStore(tmp_path / "agent-notes"),
        reminder_store=JsonAgentReminderStore(tmp_path / "agent-reminders"),
        task_store=JsonAgentTaskStore(tmp_path / "agent-tasks"),
    )

    result = ui.submit_command("/today")
    text = ui.window.result_view.toPlainText()

    assert result.success is True
    assert "今日概览" in text
    assert "待办：" in text
    assert "最近笔记：" in text
