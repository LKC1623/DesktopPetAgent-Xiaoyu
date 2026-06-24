from __future__ import annotations

from app.agent import (
    AgentController,
    AgentPlan,
    AgentRequest,
    AgentState,
    AgentTool,
    FakeAgentPlanner,
    ToolCall,
    ToolRegistry,
    ToolResult,
    ToolRisk,
)


class RecordingTool(AgentTool):
    name = "record"
    description = "Record a safe value."
    risk = ToolRisk.READ_ONLY
    argument_schema = {"value": str}

    def __init__(self, *, fail=False):
        self.calls = []
        self.fail = fail

    def execute(self, call: ToolCall) -> ToolResult:
        self.calls.append(call)
        if self.fail:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="tool failed safely",
                error_code="agent_tool_failed",
            )
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=f"recorded {call.arguments['value']}",
        )


class SideEffectTool(RecordingTool):
    name = "side"
    description = "Side effect."
    risk = ToolRisk.LOCAL_SIDE_EFFECT


def make_call(
    call_id="call-1",
    tool_name="record",
    arguments=None,
    risk=ToolRisk.READ_ONLY,
    confirmation=False,
):
    return ToolCall(
        call_id=call_id,
        tool_name=tool_name,
        arguments=arguments or {"value": "x"},
        risk=risk,
        user_confirmation_required=confirmation,
    )


def make_controller(*calls, registry=None):
    active_registry = registry or ToolRegistry()
    if active_registry.get("record") is None:
        active_registry.register(RecordingTool())
    planner = FakeAgentPlanner(AgentPlan(tool_calls=list(calls)))
    controller = AgentController(
        planner=planner,
        registry=active_registry,
    )
    return controller, planner, active_registry


def test_controller_defaults_to_idle():
    controller, _, _ = make_controller()

    assert controller.state is AgentState.IDLE


def test_request_enters_planning_then_executes_read_only_plan():
    call = make_call(arguments={"value": "hello"})
    controller, _, _ = make_controller(call)
    states = []
    controller.state_changed.connect(states.append)

    result = controller.run(AgentRequest(prompt="do it"))

    assert states[:3] == [
        AgentState.PLANNING,
        AgentState.EXECUTING,
        AgentState.COMPLETED,
    ]
    assert result.success is True
    assert result.results[0].safe_summary == "recorded hello"
    assert controller.state is AgentState.IDLE


def test_side_effect_plan_waits_for_confirmation():
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = make_call(
        call_id="side-1",
        tool_name="side",
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        confirmation=True,
    )
    controller, _, _ = make_controller(call, registry=registry)

    result = controller.run(AgentRequest(prompt="needs confirmation"))

    assert result.success is False
    assert result.error_code == "agent_confirmation_required"
    assert controller.state is AgentState.AWAITING_CONFIRMATION
    assert tool.calls == []


def test_unconfirmed_side_effect_does_not_execute():
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = make_call("side-1", "side", {"value": "x"}, ToolRisk.LOCAL_SIDE_EFFECT, True)
    controller, _, _ = make_controller(call, registry=registry)

    controller.run(AgentRequest(prompt="needs confirmation"))

    assert tool.calls == []


def test_reject_confirmation_does_not_execute():
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = make_call("side-1", "side", {"value": "x"}, ToolRisk.LOCAL_SIDE_EFFECT, True)
    controller, _, _ = make_controller(call, registry=registry)
    controller.run(AgentRequest(prompt="needs confirmation"))

    result = controller.reject("side-1")

    assert result.success is False
    assert result.error_code == "agent_confirmation_rejected"
    assert controller.state is AgentState.IDLE
    assert tool.calls == []


def test_confirm_executes_only_matching_pending_call():
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = make_call("side-1", "side", {"value": "x"}, ToolRisk.LOCAL_SIDE_EFFECT, True)
    controller, _, _ = make_controller(call, registry=registry)
    controller.run(AgentRequest(prompt="needs confirmation"))

    wrong = controller.confirm("other-call")
    result = controller.confirm("side-1")

    assert wrong.success is False
    assert wrong.error_code == "agent_confirmation_mismatch"
    assert result.success is True
    assert [stored.call_id for stored in tool.calls] == ["side-1"]
    assert controller.state is AgentState.IDLE


def test_cancel_ignores_late_confirmation():
    registry = ToolRegistry()
    tool = SideEffectTool()
    registry.register(tool)
    call = make_call("side-1", "side", {"value": "x"}, ToolRisk.LOCAL_SIDE_EFFECT, True)
    controller, _, _ = make_controller(call, registry=registry)
    controller.run(AgentRequest(prompt="needs confirmation"))

    controller.cancel()
    result = controller.confirm("side-1")

    assert result.success is False
    assert result.error_code == "agent_no_pending_confirmation"
    assert tool.calls == []


def test_more_than_three_tool_calls_is_rejected():
    calls = [make_call(f"call-{index}") for index in range(4)]
    controller, _, _ = make_controller(*calls)

    result = controller.run(AgentRequest(prompt="too much"))

    assert result.success is False
    assert result.error_code == "agent_tool_call_budget_exceeded"
    assert controller.state is AgentState.IDLE


def test_unknown_tool_errors_without_execution():
    call = make_call(tool_name="missing")
    controller, _, _ = make_controller(call)

    result = controller.run(AgentRequest(prompt="missing tool"))

    assert result.success is False
    assert result.error_code == "agent_tool_not_found"
    assert controller.state is AgentState.IDLE


def test_invalid_arguments_do_not_execute_tool():
    registry = ToolRegistry()
    tool = RecordingTool()
    registry.register(tool)
    call = make_call(arguments={"value": "ok", "extra": "nope"})
    controller, _, _ = make_controller(call, registry=registry)

    result = controller.run(AgentRequest(prompt="bad args"))

    assert result.success is False
    assert result.error_code == "agent_tool_invalid_arguments"
    assert tool.calls == []


def test_tool_error_enters_error_then_becomes_reusable():
    registry = ToolRegistry()
    registry.register(RecordingTool(fail=True))
    call = make_call()
    controller, _, _ = make_controller(call, registry=registry)

    result = controller.run(AgentRequest(prompt="will fail"))

    assert result.success is False
    assert result.error_code == "agent_tool_failed"
    assert controller.state is AgentState.IDLE


def test_cancel_is_idempotent():
    controller, _, _ = make_controller()

    first = controller.cancel()
    second = controller.cancel()

    assert first.error_code == "agent_cancelled"
    assert second.error_code == "agent_cancelled"
    assert controller.state is AgentState.IDLE


def test_second_request_is_rejected_while_awaiting_confirmation():
    registry = ToolRegistry()
    registry.register(SideEffectTool())
    call = make_call("side-1", "side", {"value": "x"}, ToolRisk.LOCAL_SIDE_EFFECT, True)
    controller, _, _ = make_controller(call, registry=registry)
    controller.run(AgentRequest(prompt="needs confirmation"))

    result = controller.run(AgentRequest(prompt="new request"))

    assert result.success is False
    assert result.error_code == "agent_run_in_progress"
