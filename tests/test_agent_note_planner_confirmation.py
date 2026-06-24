from __future__ import annotations

from datetime import datetime

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentController, AgentPlan, AgentPlanner, AgentRequest, ToolCall, ToolRisk
from app.agent.command_planner import CommandAgentPlanner
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.planner_router import AgentPlannerRouter
from app.agent.registry import ToolRegistry
from app.agent.ui_controller import AgentUiController
from app.agent.window import AgentWindow


class StaticPlanner(AgentPlanner):
    def __init__(self, plan: AgentPlan) -> None:
        self.plan_result = plan

    def plan(self, request: AgentRequest) -> AgentPlan:
        return self.plan_result


def create_note_plan(content: str = "明天下午复习数学第二章") -> AgentPlan:
    return AgentPlan(
        [
            ToolCall(
                call_id="deepseek-1",
                tool_name="create_note",
                arguments={"content": content, "title": "数学复习"},
                risk=ToolRisk.LOCAL_SIDE_EFFECT,
                user_confirmation_required=True,
            )
        ]
    )


def make_ui(qapp, tmp_path, *, task_runner=None):
    store = JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: datetime(2026, 6, 24, 16, 20, 0),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )
    registry = ToolRegistry()
    registry.register(CreateNoteTool(store))
    registry.register(ListNotesTool(store))
    registry.register(ReadNoteTool(store))
    router = AgentPlannerRouter(
        command_planner=CommandAgentPlanner(),
        natural_language_planner_factory=lambda: StaticPlanner(create_note_plan()),
        config=AgentPlannerConfig(
            natural_language_enabled=True,
            provider="deepseek",
            note_create_enabled=True,
        ),
    )
    controller = AgentController(planner=CommandAgentPlanner(), registry=registry)
    window = AgentWindow()
    ui = AgentUiController(
        window=window,
        agent_controller=controller,
        planner_router=router,
        planner_task_runner=task_runner or (lambda task: task.run()),
    )
    return window, ui, store


def test_natural_language_create_note_requires_one_time_confirmation(qapp, tmp_path):
    window, ui, store = make_ui(qapp, tmp_path)

    ui.submit_command("帮我记一下明天下午复习数学第二章")
    assert store.list_summaries() == []
    prompt = window.confirmation_label.text()

    assert "准备保存一条本地笔记" in prompt
    assert "标题：数学复习" in prompt
    assert "内容预览：明天下午复习数学第二章" in prompt
    assert "这条自然语言请求已发送到 DeepSeek 用于选择工具" in prompt
    assert str(tmp_path) not in prompt

    saved = ui.confirm("deepseek-1")
    repeated = ui.confirm("deepseek-1")

    assert saved.success is True
    assert repeated.error_code == "agent_confirmation_invalid"
    assert len(store.list_summaries()) == 1


def test_reject_cancel_and_close_do_not_write_natural_language_note(qapp, tmp_path):
    window, ui, store = make_ui(qapp, tmp_path)

    ui.submit_command("帮我记一下第一条")
    ui.reject("deepseek-1")
    ui.submit_command("帮我记一下第二条")
    ui.cancel()
    ui.submit_command("帮我记一下第三条")
    window.closed.emit()

    assert store.list_summaries() == []


def test_late_planner_result_after_cancel_cannot_create_pending_note(qapp, tmp_path):
    tasks = []
    window, ui, store = make_ui(qapp, tmp_path, task_runner=tasks.append)

    ui.submit_command("帮我记一下明天下午复习数学第二章")
    ui.cancel()
    task = tasks[0]
    task.signals.completed.emit(task.request_id, create_note_plan())
    result = ui.confirm("deepseek-1")

    assert result.error_code == "agent_confirmation_invalid"
    assert store.list_summaries() == []


def test_failed_note_tool_execute_renders_error_not_success(qapp, tmp_path, monkeypatch):
    _window, ui, store = make_ui(qapp, tmp_path)

    def fail_create(*, content: str, title: str | None = None):
        from app.agent.notes.store import AgentNoteStoreError

        raise AgentNoteStoreError("agent_note_store_failed")

    monkeypatch.setattr(store, "create", fail_create)
    ui.submit_command("帮我记一下会失败")
    result = ui.confirm("deepseek-1")

    assert result.success is False
    assert result.error_code == "agent_note_store_failed"
    assert store.list_summaries() == []
