from __future__ import annotations

import pytest

from app.agent import AgentController, AgentRequest, AgentTool, ToolCall, ToolRegistry, ToolResult, ToolRisk
from app.agent.deepseek_planner import (
    DeepSeekAgentPlanner,
    DeepSeekPlannerResponse,
    ProviderToolCall,
)
from app.agent.tools.calculator import CalculatorTool
from app.agent.tools.capabilities import ListCapabilitiesTool
from app.agent.tools.clock import CurrentTimeTool


class RecordingDeepSeekPlannerClient:
    def __init__(self, response: DeepSeekPlannerResponse | None = None):
        self.response = response or DeepSeekPlannerResponse(tool_calls=())
        self.calls = []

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


class RaisingDeepSeekPlannerClient(RecordingDeepSeekPlannerClient):
    def create_tool_plan(self, *, messages, tools, model, timeout_seconds):
        raise RuntimeError("SECRET_AGENT_KEY raw provider payload")


class SideEffectTool(AgentTool):
    name = "side_effect"
    description = "Side effect."
    risk = ToolRisk.LOCAL_SIDE_EFFECT
    argument_schema = {"value": str}

    def execute(self, call: ToolCall) -> ToolResult:
        return ToolResult(call_id=call.call_id, success=True, safe_summary="side")


def make_registry(include_side_effect: bool = False) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    if include_side_effect:
        registry.register(SideEffectTool())
    return registry


def make_planner(client, *, registry: ToolRegistry | None = None) -> DeepSeekAgentPlanner:
    return DeepSeekAgentPlanner(
        client=client,
        registry=registry or make_registry(),
        model="planner-model",
        timeout_seconds=9.0,
        max_tool_calls=1,
    )


def test_planner_sends_only_current_request_and_read_only_tool_schemas():
    client = RecordingDeepSeekPlannerClient()
    planner = make_planner(client, registry=make_registry(include_side_effect=True))

    planner.plan(
        AgentRequest(
            prompt="帮我算 12 * 7",
            metadata={
                "chat_history": "do not send",
                "profile": "do not send",
                "memory": "do not send",
            },
        )
    )

    payload = client.calls[0]
    combined_messages = "\n".join(message["content"] for message in payload["messages"])
    tool_names = [tool["function"]["name"] for tool in payload["tools"]]

    assert "帮我算 12 * 7" in combined_messages
    assert "do not send" not in combined_messages
    assert "chat_history" not in combined_messages
    assert "profile" not in combined_messages
    assert "memory" not in combined_messages
    assert sorted(tool_names) == ["calculator", "current_time", "list_capabilities"]
    assert "side_effect" not in tool_names
    assert payload["model"] == "planner-model"
    assert payload["timeout_seconds"] == 9.0


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("calculator", {"expression": "12 * (7 + 4)"}),
        ("current_time", {}),
        ("list_capabilities", {}),
    ],
)
def test_single_valid_tool_call_converts_to_agent_plan(tool_name, arguments):
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[
                ProviderToolCall(
                    provider_call_id="provider-id",
                    name=tool_name,
                    arguments=arguments,
                    risk="destructive",
                )
            ]
        )
    )
    planner = make_planner(client)

    plan = planner.plan(AgentRequest(prompt="自然语言请求"))

    assert plan.error_code == ""
    assert len(plan.tool_calls) == 1
    call = plan.tool_calls[0]
    assert call.call_id == "deepseek-1"
    assert call.call_id != "provider-id"
    assert call.tool_name == tool_name
    assert call.arguments == arguments
    assert call.risk is ToolRisk.READ_ONLY
    assert call.user_confirmation_required is False


def test_zero_tool_calls_returns_no_supported_tool():
    planner = make_planner(RecordingDeepSeekPlannerClient())

    plan = planner.plan(AgentRequest(prompt="讲个故事"))

    assert plan.error_code == "agent_no_supported_tool"


def test_multiple_tool_calls_are_rejected():
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[
                ProviderToolCall("", "calculator", {"expression": "1+1"}),
                ProviderToolCall("", "current_time", {}),
            ]
        )
    )
    planner = make_planner(client)

    plan = planner.plan(AgentRequest(prompt="算一下并告诉我时间"))

    assert plan.error_code == "agent_plan_too_many_calls"


def test_malformed_arguments_are_rejected():
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[ProviderToolCall("", "calculator", "{not json")]
        )
    )
    planner = make_planner(client)

    plan = planner.plan(AgentRequest(prompt="算一下"))

    assert plan.error_code == "agent_plan_invalid_arguments"


def test_unregistered_tool_is_left_for_registry_to_reject():
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[ProviderToolCall("", "missing_tool", {})]
        )
    )
    registry = make_registry()
    planner = make_planner(client, registry=registry)
    controller = AgentController(planner=planner, registry=registry)

    result = controller.run(AgentRequest(prompt="do something"))

    assert result.error_code == "agent_tool_not_found"


def test_unknown_arguments_are_rejected_by_registry_not_silently_fixed():
    client = RecordingDeepSeekPlannerClient(
        DeepSeekPlannerResponse(
            tool_calls=[
                ProviderToolCall(
                    "",
                    "calculator",
                    {"expression": "1+1", "extra": "nope"},
                )
            ]
        )
    )
    registry = make_registry()
    planner = make_planner(client, registry=registry)
    controller = AgentController(planner=planner, registry=registry)

    result = controller.run(AgentRequest(prompt="算一下"))

    assert result.error_code == "agent_tool_invalid_arguments"


def test_provider_failure_returns_safe_error_without_raw_payload_or_key():
    planner = make_planner(RaisingDeepSeekPlannerClient())

    plan = planner.plan(AgentRequest(prompt="anything SECRET_AGENT_KEY"))

    assert plan.error_code == "agent_planner_failed"
    assert "SECRET_AGENT_KEY" not in plan.safe_summary
    assert "raw provider payload" not in plan.safe_summary
