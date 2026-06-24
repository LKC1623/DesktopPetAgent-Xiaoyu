from __future__ import annotations

from app.agent import (
    AgentTool,
    ToolCall,
    ToolRegistry,
    ToolResult,
    ToolRisk,
)


class EchoTool(AgentTool):
    name = "echo"
    description = "Echo safe text."
    risk = ToolRisk.READ_ONLY
    argument_schema = {"text": str}

    def __init__(self):
        self.calls = []

    def execute(self, call: ToolCall) -> ToolResult:
        self.calls.append(call)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=str(call.arguments["text"]),
        )


class LocalSideEffectTool(EchoTool):
    name = "local-note"
    description = "Would create a local note."
    risk = ToolRisk.LOCAL_SIDE_EFFECT


class DestructiveTool(EchoTool):
    name = "delete-everything"
    description = "Not allowed."
    risk = ToolRisk.DESTRUCTIVE


def test_registry_registers_allowlisted_tool():
    registry = ToolRegistry()
    tool = EchoTool()

    registry.register(tool)

    assert registry.get(" echo ") is tool
    assert registry.list_capabilities() == [
        {
            "name": "echo",
            "description": "Echo safe text.",
            "risk": "read_only",
        }
    ]


def test_registry_rejects_duplicate_normalized_name():
    registry = ToolRegistry()
    registry.register(EchoTool())

    result = registry.register(EchoTool())

    assert result.success is False
    assert result.error_code == "agent_tool_duplicate"


def test_registry_returns_safe_error_for_unknown_tool():
    registry = ToolRegistry()
    call = ToolCall(
        call_id="missing-1",
        tool_name="missing",
        arguments={},
        risk=ToolRisk.READ_ONLY,
        user_confirmation_required=False,
    )

    result = registry.execute(call)

    assert result.success is False
    assert result.error_code == "agent_tool_not_found"
    assert "missing" in result.safe_summary


def test_registry_normalizes_case_and_whitespace_without_path_bypass():
    registry = ToolRegistry()
    registry.register(EchoTool())

    assert registry.get("  ECHO  ") is registry.get("echo")
    assert registry.get("../echo") is None
    assert registry.get("tools/echo") is None


def test_registry_does_not_auto_scan_files():
    registry = ToolRegistry()

    assert registry.list_capabilities() == []
    assert registry.get("calculator") is None


def test_registry_rejects_destructive_tool_registration():
    registry = ToolRegistry()

    result = registry.register(DestructiveTool())

    assert result.success is False
    assert result.error_code == "agent_destructive_tool_rejected"
    assert registry.get("delete-everything") is None


def test_registry_refuses_unconfirmed_side_effect_execution():
    registry = ToolRegistry()
    tool = LocalSideEffectTool()
    registry.register(tool)
    call = ToolCall(
        call_id="side-1",
        tool_name="local-note",
        arguments={"text": "draft"},
        risk=ToolRisk.LOCAL_SIDE_EFFECT,
        user_confirmation_required=True,
    )

    result = registry.execute(call, confirmed=False)

    assert result.success is False
    assert result.error_code == "agent_tool_confirmation_required"
    assert tool.calls == []


def test_registry_validates_arguments_before_execution():
    registry = ToolRegistry()
    tool = EchoTool()
    registry.register(tool)
    call = ToolCall(
        call_id="bad-args",
        tool_name="echo",
        arguments={"text": "ok", "unexpected": True},
        risk=ToolRisk.READ_ONLY,
        user_confirmation_required=False,
    )

    result = registry.execute(call)

    assert result.success is False
    assert result.error_code == "agent_tool_invalid_arguments"
    assert tool.calls == []
