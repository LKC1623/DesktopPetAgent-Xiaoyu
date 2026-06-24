from __future__ import annotations

from datetime import datetime

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentRequest, AgentTool, ToolCall, ToolResult, ToolRisk
from app.agent.deepseek_planner import (
    DeepSeekAgentPlanner,
    DeepSeekPlannerResponse,
    ProviderToolCall,
    planner_tool_schemas,
)
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry
from app.agent.reminders.store import JsonAgentReminderStore
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool
from app.agent.tools.status import AgentStatusTool


class RecordingDeepSeekPlannerClient:
    def __init__(self, response: DeepSeekPlannerResponse | None = None) -> None:
        self.response = response or DeepSeekPlannerResponse(tool_calls=())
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
        return self.response


class LocalSideEffectTool(AgentTool):
    name = "local_side"
    description = "Should not be exposed just because it is local."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    argument_schema = {"value": str}

    def execute(self, call: ToolCall) -> ToolResult:
        return ToolResult(call.call_id, True, "done")


class ExternalSideEffectTool(LocalSideEffectTool):
    name = "external_side"
    risk = ToolRisk.EXTERNAL_SIDE_EFFECT


def make_registry(tmp_path) -> tuple[ToolRegistry, JsonAgentNoteStore]:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    store = JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: datetime(2026, 6, 24, 16, 20, 0),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )
    registry.register(CreateNoteTool(store))
    registry.register(ListNotesTool(store))
    registry.register(ReadNoteTool(store))
    registry.register(
        AgentStatusTool(
            registry=registry,
            note_store=store,
            reminder_store=JsonAgentReminderStore(tmp_path / "agent-reminders"),
            planner_config=AgentPlannerConfig(natural_language_enabled=True, provider="deepseek"),
            api_key_configured=True,
        )
    )
    registry.register(LocalSideEffectTool())
    registry.register(ExternalSideEffectTool())
    return registry, store


def schema_names(registry: ToolRegistry, config: AgentPlannerConfig) -> list[str]:
    return [tool["function"]["name"] for tool in planner_tool_schemas(registry, config)]


def test_default_schema_excludes_note_tools(tmp_path):
    registry, _store = make_registry(tmp_path)

    names = schema_names(registry, AgentPlannerConfig())

    assert names == ["calculator", "current_time", "list_capabilities"]
    assert "agent_status" not in names


def test_read_gate_exposes_only_read_note_tools(tmp_path):
    registry, _store = make_registry(tmp_path)

    names = schema_names(
        registry,
        AgentPlannerConfig(note_read_tools_enabled=True),
    )

    assert names == [
        "calculator",
        "current_time",
        "list_capabilities",
        "list_notes",
        "read_note",
    ]
    assert "create_note" not in names


def test_create_gate_exposes_create_note_without_other_side_effect_tools(tmp_path):
    registry, _store = make_registry(tmp_path)

    tools = planner_tool_schemas(
        registry,
        AgentPlannerConfig(note_read_tools_enabled=True, note_create_enabled=True),
    )
    names = [tool["function"]["name"] for tool in tools]
    create_schema = next(tool for tool in tools if tool["function"]["name"] == "create_note")
    create_parameters = create_schema["function"]["parameters"]

    assert sorted(names) == [
        "calculator",
        "create_note",
        "current_time",
        "list_capabilities",
        "list_notes",
        "read_note",
    ]
    assert "local_side" not in names
    assert "external_side" not in names
    assert create_parameters["required"] == ["content"]
    assert sorted(create_parameters["properties"]) == ["content", "title"]
    assert "path" not in create_parameters["properties"]
    assert "filename" not in create_parameters["properties"]
    assert "confirmed" not in create_parameters["properties"]
    assert "risk" not in create_parameters["properties"]
    assert "note_id" not in create_parameters["properties"]


def test_provider_request_does_not_include_existing_note_data_or_private_context(tmp_path):
    registry, store = make_registry(tmp_path)
    store.create(content="已经保存的私密笔记")
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[ProviderToolCall("provider", "list_notes", {})]
        )
    )
    planner = DeepSeekAgentPlanner(
        client=client,
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(note_read_tools_enabled=True),
    )

    planner.plan(
        AgentRequest(
            prompt="列出我的笔记",
            metadata={
                "chat_history": "CHAT_HISTORY_SHOULD_NOT_LEAK",
                "profile": "PROFILE_SHOULD_NOT_LEAK",
                "memory": "MEMORY_SHOULD_NOT_LEAK",
                "ui_preferences": "PREFERENCES_SHOULD_NOT_LEAK",
                "api_key": "SECRET_NOTE_KEY",
            },
        )
    )

    payload_text = repr(client.calls[0])
    assert "列出我的笔记" in payload_text
    assert "已经保存的私密笔记" not in payload_text
    assert "11111111-1111-4111-8111-111111111111" not in payload_text
    assert str(tmp_path) not in payload_text
    assert "CHAT_HISTORY_SHOULD_NOT_LEAK" not in payload_text
    assert "PROFILE_SHOULD_NOT_LEAK" not in payload_text
    assert "MEMORY_SHOULD_NOT_LEAK" not in payload_text
    assert "PREFERENCES_SHOULD_NOT_LEAK" not in payload_text
    assert "SECRET_NOTE_KEY" not in payload_text
