from __future__ import annotations

import ast
from decimal import Decimal, DivisionByZero, InvalidOperation

from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.state import ToolRisk


class CalculatorTool(AgentTool):
    name = "calculator"
    description = "Safely evaluate basic arithmetic."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema = {"expression": str}

    def __init__(
        self,
        *,
        max_expression_length: int = 120,
        max_power_exponent: int = 10,
    ) -> None:
        self.max_expression_length = max_expression_length
        self.max_power_exponent = max_power_exponent

    def execute(self, call: ToolCall) -> ToolResult:
        expression = str(call.arguments.get("expression", ""))
        if len(expression) > self.max_expression_length:
            return self._error(
                call.call_id,
                "agent_calculator_expression_too_large",
            )
        try:
            parsed = ast.parse(expression, mode="eval")
            value = self._evaluate(parsed.body)
        except ZeroDivisionError:
            return self._error(
                call.call_id,
                "agent_calculator_division_by_zero",
            )
        except (ValueError, SyntaxError, TypeError, InvalidOperation, DivisionByZero):
            return self._error(
                call.call_id,
                "agent_calculator_invalid_expression",
            )
        summary, data_value = self._format_value(value)
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary=summary,
            data={"value": data_value},
        )

    def _evaluate(self, node: ast.AST) -> Decimal:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValueError("unsupported literal")
            return Decimal(str(node.value))
        if isinstance(node, ast.UnaryOp):
            value = self._evaluate(node.operand)
            if isinstance(node.op, ast.UAdd):
                return value
            if isinstance(node.op, ast.USub):
                return -value
            raise ValueError("unsupported unary operator")
        if isinstance(node, ast.BinOp):
            left = self._evaluate(node.left)
            right = self._evaluate(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if right == 0:
                    raise ZeroDivisionError
                return left / right
            if isinstance(node.op, ast.Pow):
                if right != right.to_integral_value():
                    raise ValueError("exponent must be integral")
                exponent = int(right)
                if abs(exponent) > self.max_power_exponent:
                    raise ValueError("exponent too large")
                return left**exponent
            raise ValueError("unsupported binary operator")
        raise ValueError("unsupported expression")

    def _format_value(self, value: Decimal) -> tuple[str, int | float]:
        if value == value.to_integral_value():
            integer = int(value)
            return str(integer), integer
        normalized = value.normalize()
        return format(normalized, "f"), float(normalized)

    def _error(self, call_id: str, error_code: str) -> ToolResult:
        return ToolResult(
            call_id=call_id,
            success=False,
            safe_summary="Calculator could not evaluate the expression safely.",
            error_code=error_code,
        )
