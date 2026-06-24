from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.agent_planner_config import load_agent_planner_config  # noqa: E402
from ai.llm_config import load_llm_config  # noqa: E402
from app.agent.deepseek_planner import DeepSeekAgentPlanner, DeepSeekToolPlanningClient  # noqa: E402
from app.agent.models import AgentRequest  # noqa: E402
from app.agent.registry import ToolRegistry  # noqa: E402
from app.agent.tools.calculator import CalculatorTool  # noqa: E402
from app.agent.tools.capabilities import ListCapabilitiesTool  # noqa: E402
from app.agent.tools.clock import CurrentTimeTool  # noqa: E402


CONFIRM_FLAG = "--i-understand-this-sends-text-to-deepseek"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Manual DeepSeek Agent planner smoke test. "
            "This sends the current Agent request and read-only tool schemas to DeepSeek."
        )
    )
    parser.add_argument(
        CONFIRM_FLAG,
        action="store_true",
        dest="confirmed",
        help="Required confirmation that this connects to DeepSeek.",
    )
    parser.add_argument("--request", default="", help="Agent request text to plan.")
    parser.add_argument("--model", default="", help="Override planner model.")
    parser.add_argument(
        "--env-file",
        default="",
        help="Optional env file path. Tests pass a missing file to avoid real .env.",
    )
    return parser.parse_args(argv)


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(ListCapabilitiesTool(registry))
    return registry


def sanitized_arguments(arguments: Mapping[str, object]) -> str:
    safe_values: dict[str, object] = {}
    for key, value in arguments.items():
        if isinstance(value, str):
            safe_values[key] = value[:80]
        elif isinstance(value, (int, float, bool)) or value is None:
            safe_values[key] = value
        else:
            safe_values[key] = "<omitted>"
    return json.dumps(safe_values, ensure_ascii=False, sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.confirmed:
        print(
            f"Missing confirmation flag: {CONFIRM_FLAG}",
            file=sys.stderr,
        )
        return 2

    request_text = str(args.request or "")
    env_path = Path(args.env_file) if args.env_file else None
    planner_config = load_agent_planner_config(env_path=env_path, environ=os.environ)
    llm_config = load_llm_config(env_path=env_path, environ=os.environ)
    selected_model = args.model.strip() or planner_config.model or llm_config.deepseek_model

    print("WARNING: this manual smoke test may connect to DeepSeek and use quota.")
    print("It sends only the current Agent request and read-only tool schemas.")
    print("It does not execute tools, print API keys, print the request, or write files.")
    print(f"request_length: {len(request_text)}")
    print(f"selected_model: {selected_model}")

    if not llm_config.deepseek_api_key.strip():
        print("safe_error_code: deepseek_missing_api_key")
        return 1

    planner = DeepSeekAgentPlanner(
        client=DeepSeekToolPlanningClient(
            api_key=llm_config.deepseek_api_key,
            base_url=llm_config.deepseek_base_url,
        ),
        registry=build_registry(),
        model=selected_model,
        timeout_seconds=planner_config.timeout_seconds,
        max_tool_calls=planner_config.max_tool_calls,
    )
    plan = planner.plan(AgentRequest(prompt=request_text))
    if plan.error_code:
        print(f"safe_error_code: {plan.error_code}")
        return 1
    if not plan.tool_calls:
        print("safe_error_code: agent_no_supported_tool")
        return 1

    call = plan.tool_calls[0]
    print(f"selected_tool: {call.tool_name}")
    print(f"sanitized_arguments: {sanitized_arguments(call.arguments)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
