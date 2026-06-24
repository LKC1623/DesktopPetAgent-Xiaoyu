from __future__ import annotations

from datetime import datetime

from app.agent import ToolCall, ToolRegistry, ToolRisk
from app.agent.tools import (
    CalculatorTool,
    CurrentTimeTool,
    ListCapabilitiesTool,
)


def make_call(tool_name: str, arguments=None):
    return ToolCall(
        call_id="tool-1",
        tool_name=tool_name,
        arguments=arguments or {},
        risk=ToolRisk.READ_ONLY,
        user_confirmation_required=False,
    )


def test_calculator_computes_basic_arithmetic():
    tool = CalculatorTool()

    result = tool.execute(
        make_call("calculator", {"expression": "1 + 2 * (3 + 4) / 2"})
    )

    assert result.success is True
    assert result.data["value"] == 8
    assert result.safe_summary == "8"


def test_calculator_supports_bounded_power():
    tool = CalculatorTool()

    result = tool.execute(make_call("calculator", {"expression": "2 ** 8"}))

    assert result.success is True
    assert result.data["value"] == 256


def test_calculator_rejects_code_execution_expression():
    tool = CalculatorTool()

    result = tool.execute(
        make_call(
            "calculator",
            {"expression": "__import__('os').system('echo no')"},
        )
    )

    assert result.success is False
    assert result.error_code == "agent_calculator_invalid_expression"


def test_calculator_rejects_attributes_and_function_calls():
    tool = CalculatorTool()

    for expression in ("(1).__class__", "round(1.2)"):
        result = tool.execute(make_call("calculator", {"expression": expression}))
        assert result.success is False
        assert result.error_code == "agent_calculator_invalid_expression"


def test_calculator_rejects_too_long_expression():
    tool = CalculatorTool(max_expression_length=8)

    result = tool.execute(make_call("calculator", {"expression": "1 + 2 + 3 + 4"}))

    assert result.success is False
    assert result.error_code == "agent_calculator_expression_too_large"


def test_calculator_reports_division_by_zero_safely():
    tool = CalculatorTool()

    result = tool.execute(make_call("calculator", {"expression": "1 / 0"}))

    assert result.success is False
    assert result.error_code == "agent_calculator_division_by_zero"


def test_current_time_uses_injected_clock():
    fixed = datetime(2026, 6, 24, 9, 30, 5)
    tool = CurrentTimeTool(clock=lambda: fixed)

    result = tool.execute(make_call("current_time"))

    assert result.success is True
    assert result.data == {
        "iso": "2026-06-24T09:30:05",
        "date": "2026-06-24",
        "time": "09:30:05",
    }
    assert "2026-06-24 09:30:05" in result.safe_summary


def test_capabilities_expose_only_safe_metadata():
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool(clock=lambda: datetime(2026, 6, 24)))
    tool = ListCapabilitiesTool(registry)

    result = tool.execute(make_call("list_capabilities"))

    assert result.success is True
    assert result.data["capabilities"] == [
        {
            "name": "calculator",
            "description": "Safely evaluate basic arithmetic.",
            "risk": "read_only",
        },
        {
            "name": "current_time",
            "description": "Return the current local date and time.",
            "risk": "read_only",
        },
    ]
    assert "CalculatorTool" not in result.safe_summary
    assert "app.agent" not in result.safe_summary
    assert "\\" not in result.safe_summary
