from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from app.agent.models import ToolResult
from app.agent.state import AgentState


@dataclass(frozen=True, slots=True)
class AgentLocale:
    code: str


AgentLocale.DEFAULT = "zh_CN"


class AgentTextCatalog:
    WINDOW_TITLE = "小雨 Agent 控制台"
    RUN_BUTTON = "执行"
    CANCEL_BUTTON = "取消"
    CONFIRM_BUTTON = "允许一次"
    REJECT_BUTTON = "拒绝"
    PLACEHOLDER = "输入任务，例如：帮我算一下 18 * (35 + 7)"
    RUNNING_STATUS = "正在规划……"
    COMPLETED_STATUS = "已完成"
    ERROR_STATUS = "出错"
    CANCELLED_STATUS = "已取消"
    TOOL_TASK_BOUNDARY = (
        "我现在主要负责执行工具任务，例如计算、查看时间和列出能力。普通聊天请使用小雨聊天窗口。"
    )


STATE_TEXT = {
    AgentState.IDLE: "就绪",
    AgentState.PLANNING: "正在理解你的任务……",
    AgentState.AWAITING_CONFIRMATION: "等待你的确认",
    AgentState.EXECUTING: "正在执行……",
    AgentState.COMPLETED: "已完成",
    AgentState.ERROR: "执行失败",
    AgentState.CANCELLED: "已取消",
}


ERROR_TEXT = {
    "agent_natural_language_disabled": (
        "自然语言任务规划尚未启用。你仍然可以使用 /calc、/time、/tools 或 /help。"
    ),
    "agent_planner_provider_unsupported": "当前配置的 Agent 规划服务不可用。",
    "deepseek_missing_api_key": "尚未配置 DeepSeek API Key。",
    "agent_no_supported_tool": (
        "我理解了你的请求，但目前还没有适合执行它的工具。你可以输入 /tools 查看现有能力。"
    ),
    "agent_plan_too_many_calls": "这个任务需要多个步骤，当前版本暂时只能一次执行一个工具。",
    "agent_plan_invalid_arguments": "规划出的工具参数无效，请换一种说法重试。",
    "agent_tool_not_found": "当前没有这个工具。",
    "agent_tool_invalid_arguments": "工具参数不正确，请检查输入。",
    "agent_planner_timeout": "任务规划超时，请稍后重试。",
    "agent_command_unknown": "无法识别这个命令。输入 /help 查看可用命令。",
    "agent_command_empty": "请输入任务或命令。",
    "agent_command_too_long": "输入内容过长，请缩短后重试。",
    "agent_calculator_invalid_expression": "算式格式不正确。",
    "agent_calculator_division_by_zero": "不能除以零。",
    "agent_calculator_expression_too_large": "算式过长或过于复杂。",
    "agent_planner_failed": "任务规划失败，请稍后重试。",
    "agent_planner_provider_error": "当前配置的 Agent 规划服务不可用。",
    "agent_run_in_progress": "已有任务正在执行，请稍候。",
    "agent_cancelled": "已取消。",
}


TOOL_NAMES = {
    "calculator": "计算器",
    "current_time": "当前时间",
    "list_capabilities": "能力列表",
}


TOOL_DESCRIPTIONS = {
    "calculator": "计算基础算式",
    "current_time": "查看当前本地时间",
    "list_capabilities": "列出当前可用能力",
}


def localize_agent_state(state: AgentState) -> str:
    return STATE_TEXT.get(state, "就绪")


def localize_agent_error(error_code: str) -> str:
    return ERROR_TEXT.get(error_code, "操作未能完成，请稍后重试。")


def localize_tool_name(tool_name: str) -> str:
    return TOOL_NAMES.get(tool_name, tool_name)


def localize_tool_description(tool_name: str, fallback: str = "") -> str:
    return TOOL_DESCRIPTIONS.get(tool_name, fallback)


def format_agent_help() -> str:
    return "\n".join(
        [
            "可用命令：",
            "/calc <算式>",
            "/time",
            "/tools",
            "/help",
        ]
    )


def format_tool_result(result: ToolResult) -> str:
    if not result.success:
        return localize_agent_error(result.error_code)
    if result.call_id and result.data:
        if "value" in result.data:
            return f"计算结果：{result.safe_summary}"
        if "iso" in result.data:
            return f"当前时间：{_format_chinese_datetime(result.data)}"
        if "capabilities" in result.data:
            return _format_capabilities(result.data["capabilities"])
    return result.safe_summary


def format_agent_result_error(error_code: str) -> str:
    if error_code == "agent_no_supported_tool":
        return AgentTextCatalog.TOOL_TASK_BOUNDARY
    return localize_agent_error(error_code)


def _format_chinese_datetime(data: Mapping[str, object]) -> str:
    iso_value = str(data.get("iso") or "")
    try:
        current = datetime.fromisoformat(iso_value)
    except ValueError:
        date_text = str(data.get("date") or "")
        time_text = str(data.get("time") or "")
        return f"{date_text} {time_text}".strip()
    return (
        f"{current.year}年{current.month}月{current.day}日 "
        f"{current.hour:02d}:{current.minute:02d}:{current.second:02d}"
    )


def _format_capabilities(raw_capabilities: object) -> str:
    lines = ["我目前可以："]
    if not isinstance(raw_capabilities, list):
        return "\n".join(lines)
    for item in raw_capabilities:
        if not isinstance(item, Mapping):
            continue
        tool_name = str(item.get("name") or "")
        description = localize_tool_description(tool_name)
        if description:
            lines.append(f"- {description}")
    return "\n".join(lines)
