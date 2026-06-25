from __future__ import annotations

from datetime import datetime, timezone

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.deepseek_planner import (
    DeepSeekAgentPlanner,
    DeepSeekPlannerResponse,
    ProviderToolCall,
    planner_tool_schemas,
)
from app.agent.models import AgentRequest
from app.agent.registry import ToolRegistry
from app.agent.tasks.store import JsonAgentTaskStore
from app.agent.tasks.tools import (
    CompleteTaskTool,
    CreateTaskTool,
    ListTasksTool,
    ReadTaskTool,
    TaskHelpTool,
)
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool


class RecordingDeepSeekPlannerClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def create_tool_plan(self, *, messages, tools, model, timeout_seconds):
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "model": model,
                "timeout_seconds": timeout_seconds,
            }
        )
        return DeepSeekPlannerResponse(
            tool_calls=[ProviderToolCall("provider", "list_capabilities", {})]
        )


def make_registry(tmp_path) -> tuple[ToolRegistry, JsonAgentTaskStore]:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    store = JsonAgentTaskStore(
        tmp_path / "agent-tasks",
        clock=lambda: datetime(2026, 6, 25, 9, 30, tzinfo=timezone.utc),
        uuid_factory=lambda: "33333333-3333-4333-8333-333333333333",
    )
    registry.register(CreateTaskTool(store))
    registry.register(ListTasksTool(store))
    registry.register(ReadTaskTool(store))
    registry.register(CompleteTaskTool(store))
    registry.register(TaskHelpTool())
    return registry, store


def test_deepseek_schema_does_not_include_task_tools_by_default(tmp_path):
    registry, _store = make_registry(tmp_path)

    names = [
        tool["function"]["name"]
        for tool in planner_tool_schemas(registry, AgentPlannerConfig())
    ]

    assert names == ["calculator", "current_time", "list_capabilities"]
    assert "create_task" not in names
    assert "list_tasks" not in names
    assert "read_task" not in names
    assert "complete_task" not in names


def test_deepseek_request_does_not_include_existing_task_data(tmp_path):
    registry, store = make_registry(tmp_path)
    store.create(title="PRIVATE_TASK_TITLE", notes="PRIVATE_TASK_NOTES")
    client = RecordingDeepSeekPlannerClient()
    planner = DeepSeekAgentPlanner(
        client=client,
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
    )

    planner.plan(
        AgentRequest(
            prompt="帮我算 1+1",
            metadata={
                "chat_history": "CHAT_HISTORY_SHOULD_NOT_LEAK",
                "profile": "PROFILE_SHOULD_NOT_LEAK",
                "memory": "MEMORY_SHOULD_NOT_LEAK",
            },
        )
    )

    payload_text = repr(client.calls[0])
    assert "帮我算 1+1" in payload_text
    assert "PRIVATE_TASK_TITLE" not in payload_text
    assert "PRIVATE_TASK_NOTES" not in payload_text
    assert "33333333-3333-4333-8333-333333333333" not in payload_text
    assert str(tmp_path) not in payload_text
    assert "CHAT_HISTORY_SHOULD_NOT_LEAK" not in payload_text
    assert "PROFILE_SHOULD_NOT_LEAK" not in payload_text
    assert "MEMORY_SHOULD_NOT_LEAK" not in payload_text
