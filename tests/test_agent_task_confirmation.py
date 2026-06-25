from __future__ import annotations

from datetime import datetime, timezone

from app.agent.controller import AgentController
from app.agent.fakes import FakeAgentPlanner
from app.agent.models import AgentPlan, AgentRequest, ToolCall
from app.agent.registry import ToolRegistry
from app.agent.state import ToolRisk
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.tasks.tools import CompleteTaskTool, CreateTaskTool, ListTasksTool


NOW = datetime(2026, 6, 25, 9, 30, tzinfo=timezone.utc)


def make_store(tmp_path) -> JsonAgentTaskStore:
    return JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: NOW,
        uuid_factory=lambda: "33333333-3333-4333-8333-333333333333",
    )


def make_controller(store, plan: AgentPlan) -> AgentController:
    registry = ToolRegistry()
    registry.register(CreateTaskTool(store))
    registry.register(CompleteTaskTool(store))
    registry.register(ListTasksTool(store))
    return AgentController(planner=FakeAgentPlanner(plan), registry=registry)


def create_task_plan(title: str = "复习概率论") -> AgentPlan:
    return AgentPlan(
        tool_calls=[
            ToolCall(
                "task-create-1",
                "create_task",
                {"title": title},
                ToolRisk.LOCAL_SIDE_EFFECT,
                True,
            )
        ]
    )


def complete_task_plan(task_id: str) -> AgentPlan:
    return AgentPlan(
        tool_calls=[
            ToolCall(
                "task-done-1",
                "complete_task",
                {"task_id": task_id},
                ToolRisk.LOCAL_SIDE_EFFECT,
                True,
            )
        ]
    )


def test_create_task_waits_for_exact_one_time_confirmation(tmp_path):
    store = make_store(tmp_path)
    controller = make_controller(store, create_task_plan())

    pending = controller.run(AgentRequest(prompt="/task add 复习概率论"))
    wrong = controller.confirm("wrong-call")
    saved = controller.confirm("task-create-1")
    repeated = controller.confirm("task-create-1")

    assert pending.error_code == "agent_confirmation_required"
    assert wrong.error_code == "agent_confirmation_invalid"
    assert saved.success is True
    assert repeated.error_code == "agent_confirmation_invalid"
    assert len(store.list_summaries()) == 1


def test_reject_and_cancel_do_not_create_task(tmp_path):
    store = make_store(tmp_path)
    controller = make_controller(store, create_task_plan("第一条"))

    controller.run(AgentRequest(prompt="/task add 第一条"))
    rejected = controller.reject("task-create-1")
    late_after_reject = controller.confirm("task-create-1")
    controller.run(AgentRequest(prompt="/task add 第二条"))
    controller.cancel()
    late_after_cancel = controller.confirm("task-create-1")

    assert rejected.error_code == "agent_confirmation_rejected"
    assert late_after_reject.error_code == "agent_confirmation_invalid"
    assert late_after_cancel.error_code == "agent_confirmation_invalid"
    assert store.list_summaries() == []


def test_complete_task_requires_separate_confirmation(tmp_path):
    store = make_store(tmp_path)
    created = store.create(title="复习概率论")
    controller = make_controller(store, complete_task_plan(created.task_id))

    pending = controller.run(AgentRequest(prompt="/task done"))
    assert pending.error_code == "agent_confirmation_required"
    assert store.read(created.task_id).status.value == "open"

    result = controller.confirm("task-done-1")

    assert result.success is True
    assert store.read(created.task_id).status.value == "completed"


def test_confirmation_cannot_authorize_another_task(tmp_path):
    store = make_store(tmp_path)
    created = store.create(title="复习概率论")
    controller = make_controller(store, complete_task_plan(created.task_id))
    controller.run(AgentRequest(prompt="/task done"))

    wrong = controller.confirm("other-call")

    assert wrong.error_code == "agent_confirmation_invalid"
    assert store.read(created.task_id).status.value == "open"
