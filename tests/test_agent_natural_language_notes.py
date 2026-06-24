from __future__ import annotations

from datetime import datetime

from ai.agent_planner_config import AgentPlannerConfig
from app.agent import AgentController, AgentRequest, ToolRisk
from app.agent.deepseek_planner import (
    DeepSeekAgentPlanner,
    DeepSeekPlannerResponse,
    ProviderToolCall,
)
from app.agent.notes.store import JsonAgentNoteStore
from app.agent.notes.tools import CreateNoteTool, ListNotesTool, ReadNoteTool
from app.agent.registry import ToolRegistry


class RecordingDeepSeekPlannerClient:
    def __init__(self, response: DeepSeekPlannerResponse) -> None:
        self.response = response
        self.calls = []

    def create_tool_plan(self, *, messages, tools, model, timeout_seconds):
        self.calls.append({"messages": messages, "tools": tools})
        return self.response


def make_note_registry(tmp_path) -> tuple[ToolRegistry, JsonAgentNoteStore]:
    store = JsonAgentNoteStore(
        tmp_path / "agent-notes",
        clock=lambda: datetime(2026, 6, 24, 16, 20, 0),
        uuid_factory=lambda: "11111111-1111-4111-8111-111111111111",
    )
    registry = ToolRegistry()
    registry.register(CreateNoteTool(store))
    registry.register(ListNotesTool(store))
    registry.register(ReadNoteTool(store))
    return registry, store


def make_planner(tmp_path, response: DeepSeekPlannerResponse) -> DeepSeekAgentPlanner:
    registry, _store = make_note_registry(tmp_path)
    return DeepSeekAgentPlanner(
        client=RecordingDeepSeekPlannerClient(response),
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(
            note_read_tools_enabled=True,
            note_create_enabled=True,
        ),
    )


def test_create_note_plan_uses_registry_risk_and_local_call_id(tmp_path):
    planner = make_planner(
        tmp_path,
        DeepSeekPlannerResponse(
            tool_calls=[
                ProviderToolCall(
                    "provider-call",
                    "create_note",
                    {"content": "明天下午复习数学", "title": "数学复习"},
                    risk="read_only",
                )
            ]
        ),
    )

    plan = planner.plan(AgentRequest(prompt="帮我记一下明天下午复习数学"))

    assert plan.error_code == ""
    call = plan.tool_calls[0]
    assert call.call_id == "deepseek-1"
    assert call.call_id != "provider-call"
    assert call.tool_name == "create_note"
    assert call.arguments == {"content": "明天下午复习数学", "title": "数学复习"}
    assert call.risk is ToolRisk.LOCAL_SIDE_EFFECT
    assert call.user_confirmation_required is True


def test_list_and_read_note_plans_remain_read_only(tmp_path):
    list_plan = make_planner(
        tmp_path,
        DeepSeekPlannerResponse(
            [ProviderToolCall("provider", "list_notes", {}, risk="destructive")]
        ),
    ).plan(AgentRequest(prompt="列出我的笔记"))
    note_id = "550e8400-e29b-41d4-a716-446655440000"
    read_plan = make_planner(
        tmp_path,
        DeepSeekPlannerResponse(
            [ProviderToolCall("provider", "read_note", {"note_id": note_id})]
        ),
    ).plan(AgentRequest(prompt=f"读取笔记 {note_id}"))

    assert list_plan.tool_calls[0].risk is ToolRisk.READ_ONLY
    assert list_plan.tool_calls[0].user_confirmation_required is False
    assert read_plan.tool_calls[0].arguments == {"note_id": note_id}
    assert read_plan.tool_calls[0].risk is ToolRisk.READ_ONLY


def test_disabled_create_gate_rejects_provider_create_note_even_if_returned(tmp_path):
    registry, _store = make_note_registry(tmp_path)
    planner = DeepSeekAgentPlanner(
        client=RecordingDeepSeekPlannerClient(
            DeepSeekPlannerResponse(
                [ProviderToolCall("provider", "create_note", {"content": "x"})]
            )
        ),
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(note_create_enabled=False),
    )

    plan = planner.plan(AgentRequest(prompt="帮我记一下 x"))

    assert plan.error_code == "agent_no_supported_tool"


def test_missing_note_id_is_rejected_by_registry_without_guessing(tmp_path):
    registry, _store = make_note_registry(tmp_path)
    planner = DeepSeekAgentPlanner(
        client=RecordingDeepSeekPlannerClient(
            DeepSeekPlannerResponse([ProviderToolCall("provider", "read_note", {})])
        ),
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(note_read_tools_enabled=True),
    )
    controller = AgentController(planner=planner, registry=registry)

    result = controller.run(AgentRequest(prompt="读取笔记"))

    assert result.error_code == "agent_tool_invalid_arguments"


def test_provider_path_arguments_are_rejected_by_registry(tmp_path):
    registry, _store = make_note_registry(tmp_path)
    planner = DeepSeekAgentPlanner(
        client=RecordingDeepSeekPlannerClient(
            DeepSeekPlannerResponse(
                [
                    ProviderToolCall(
                        "provider",
                        "create_note",
                        {"content": "x", "path": "../memory/profile.json"},
                    )
                ]
            )
        ),
        registry=registry,
        model="planner-model",
        timeout_seconds=5.0,
        tool_exposure_config=AgentPlannerConfig(note_create_enabled=True),
    )
    controller = AgentController(planner=planner, registry=registry)

    result = controller.run(AgentRequest(prompt="帮我记一下 x"))

    assert result.error_code == "agent_tool_invalid_arguments"


def test_no_supported_tool_and_bad_provider_payloads_stay_safe(tmp_path):
    no_tool = make_planner(tmp_path, DeepSeekPlannerResponse()).plan(
        AgentRequest(prompt="你好")
    )
    many_tools = make_planner(
        tmp_path,
        DeepSeekPlannerResponse(
            [
                ProviderToolCall("one", "list_notes", {}),
                ProviderToolCall("two", "read_note", {"note_id": "x"}),
            ]
        ),
    ).plan(AgentRequest(prompt="列出并读取笔记"))
    bad_json = make_planner(
        tmp_path,
        DeepSeekPlannerResponse(
            [ProviderToolCall("provider", "create_note", "{not json")]
        ),
    ).plan(AgentRequest(prompt="帮我记一下 x"))

    assert no_tool.error_code == "agent_no_supported_tool"
    assert many_tools.error_code == "agent_plan_too_many_calls"
    assert bad_json.error_code == "agent_plan_invalid_arguments"


def test_system_instruction_prevents_ambiguous_memory_requests_from_creating_notes():
    from app.agent.deepseek_planner import SYSTEM_INSTRUCTION

    assert "帮我记一下" in SYSTEM_INSTRUCTION
    assert "你还记得" in SYSTEM_INSTRUCTION
    assert "不要选择 create_note" in SYSTEM_INSTRUCTION
