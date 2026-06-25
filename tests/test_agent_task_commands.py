from __future__ import annotations

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.command_planner import CommandAgentPlanner
from app.agent.models import AgentRequest
from app.agent.planner_router import AgentPlannerRouter
from app.agent.state import ToolRisk
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.ui_controller import build_default_agent_ui_controller


def plan_for(command: str):
    return CommandAgentPlanner().plan(AgentRequest(prompt=command))


def test_task_add_command_creates_confirmed_local_side_effect_call():
    plan = plan_for("/task add 复习概率论第二章")

    assert plan.error_code == ""
    call = plan.tool_calls[0]
    assert call.tool_name == "create_task"
    assert call.arguments == {"title": "复习概率论第二章", "priority": "normal"}
    assert call.risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert call.user_confirmation_required is True


def test_task_add_command_parses_priority_prefix():
    high = plan_for("/task add high 完成桌宠 Agent Phase 8")
    low = plan_for("/task add low 整理错题")

    assert high.tool_calls[0].arguments == {
        "title": "完成桌宠 Agent Phase 8",
        "priority": "high",
    }
    assert low.tool_calls[0].arguments == {"title": "整理错题", "priority": "low"}


def test_task_add_rejects_chained_slash_command_without_confirmation():
    plan = plan_for("/task add 复习 /tasks")

    assert plan.tool_calls == ()
    assert plan.error_code == "agent_command_chained_not_supported"


def test_task_read_list_done_and_help_commands():
    task_id = "33333333-3333-4333-8333-333333333333"

    list_plan = plan_for("/tasks")
    show_plan = plan_for(f"/task show {task_id}")
    done_plan = plan_for(f"/task done {task_id}")
    help_plan = plan_for("/task help")

    assert list_plan.tool_calls[0].tool_name == "list_tasks"
    assert list_plan.tool_calls[0].risk is ToolRisk.READ_ONLY
    assert show_plan.tool_calls[0].tool_name == "read_task"
    assert show_plan.tool_calls[0].arguments == {"task_id": task_id}
    assert done_plan.tool_calls[0].tool_name == "complete_task"
    assert done_plan.tool_calls[0].arguments == {"task_id": task_id}
    assert done_plan.tool_calls[0].risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert help_plan.tool_calls[0].tool_name == "task_help"


def test_empty_task_commands_are_rejected_safely():
    assert plan_for("/task add").error_code == "agent_task_title_empty"
    assert plan_for("/task show").error_code == "agent_task_not_found"
    assert plan_for("/task done").error_code == "agent_task_not_found"


def test_task_slash_commands_do_not_create_deepseek_client():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    for command in [
        "/task add high 完成 Phase 8",
        "/tasks",
        "/task show 33333333-3333-4333-8333-333333333333",
        "/task done 33333333-3333-4333-8333-333333333333",
        "/task help",
    ]:
        plan = router.plan(AgentRequest(prompt=command))
        assert plan.error_code == ""

    assert created == []


def test_natural_language_task_returns_disabled_error_without_deepseek():
    created = []
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: created.append(True),
        config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    plan = router.plan(AgentRequest(prompt="帮我添加一个任务：复习概率论"))

    assert plan.error_code == "agent_task_natural_language_disabled"
    assert created == []


def test_default_agent_ui_controller_uses_injected_task_store(qapp, tmp_path):
    store = JsonAgentTaskStore(tmp_path / "agent-tasks")
    ui = build_default_agent_ui_controller(task_store=store)

    ui.submit_command("/task add high 测试待办")
    ui.confirm("command-1")

    assert store.list_summaries()[0].title == "测试待办"
    assert store.list_summaries()[0].priority.value == "high"
