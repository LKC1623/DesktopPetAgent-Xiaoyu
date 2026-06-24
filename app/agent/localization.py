from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from app.agent.models import ToolCall, ToolResult
from app.agent.state import AgentState, ToolRisk


@dataclass(frozen=True, slots=True)
class AgentLocale:
    code: str


AgentLocale.DEFAULT = "zh_CN"


class AgentTextCatalog:
    WINDOW_TITLE = "小雨 Agent 控制台"
    RUN_BUTTON = "执行"
    CANCEL_BUTTON = "取消"
    CONFIRM_BUTTON = "确认一次"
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
    "agent_note_planning_disabled": (
        "自然语言笔记功能尚未启用。你可以使用 /note add 完全离线保存笔记。"
    ),
    "agent_note_create_planning_disabled": (
        "自然语言创建笔记尚未启用。你可以使用 /note add 完全离线保存。"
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
    "agent_confirmation_invalid": "当前确认已失效，请重新提交任务。",
    "agent_confirmation_rejected": "已拒绝。",
    "agent_note_content_empty": "笔记内容不能为空。",
    "agent_note_content_too_long": "笔记内容过长。",
    "agent_note_limit_reached": "笔记数量已达到上限。",
    "agent_note_not_found": "没有找到这条笔记。",
    "agent_note_store_failed": "笔记保存失败，原有数据未受影响。",
}


TOOL_NAMES = {
    "calculator": "计算器",
    "current_time": "当前时间",
    "list_capabilities": "能力列表",
    "create_note": "创建本地笔记",
    "list_notes": "本地笔记列表",
    "read_note": "读取本地笔记",
}


TOOL_DESCRIPTIONS = {
    "calculator": "计算基础算式",
    "current_time": "查看当前本地时间",
    "list_capabilities": "列出当前可用能力",
    "create_note": "保存一条本地笔记",
    "list_notes": "列出本地笔记",
    "read_note": "读取一条本地笔记",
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
            "/note add <内容>",
            "/notes",
            "/note show <note_id>",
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
        if "note" in result.data:
            return _format_note(str(result.data.get("operation") or ""), result.data["note"])
        if "notes" in result.data:
            return _format_notes(result.data["notes"])
    return result.safe_summary


def format_agent_result_error(error_code: str) -> str:
    if error_code == "agent_no_supported_tool":
        return AgentTextCatalog.TOOL_TASK_BOUNDARY
    return localize_agent_error(error_code)


def format_tool_confirmation(call: ToolCall) -> str:
    if call.tool_name == "create_note":
        content = str(call.arguments.get("content") or "")
        title = str(call.arguments.get("title") or "").strip() or "无标题"
        preview = _preview_text(content)
        lines = [
            "准备保存一条本地笔记",
            f"标题：{_preview_text(title)}",
            f"内容长度：{len(content)}",
            f"内容预览：{preview}",
            "风险：会在本机创建数据",
        ]
        if call.call_id.startswith("deepseek-"):
            lines.extend(
                [
                    "说明：",
                    "这条自然语言请求已发送到 DeepSeek 用于选择工具。",
                    "笔记只会在你点击“确认一次”后保存到本机。",
                ]
            )
        else:
            lines.extend(
                [
                    "说明：",
                    "使用 /note add 可以完全离线保存笔记。",
                    "笔记只会在你点击“确认一次”后保存到本机。",
                ]
            )
        return "\n".join(lines)
    risk_text = "会在本机创建数据" if call.risk is ToolRisk.LOCAL_SIDE_EFFECT else "需要确认"
    return "\n".join(
        [
            f"准备执行：{localize_tool_name(call.tool_name)}",
            f"风险：{risk_text}",
        ]
    )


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


def _format_note(operation: str, raw_note: object) -> str:
    if not isinstance(raw_note, Mapping):
        return "笔记已保存。"
    if operation == "read_note":
        return "\n".join(
            [
                f"笔记：{str(raw_note.get('title') or '')}",
                f"创建时间：{_format_note_datetime(str(raw_note.get('created_at') or ''))}",
                "内容：",
                str(raw_note.get("content") or ""),
            ]
        )
    return "笔记已保存。"


def _format_notes(raw_notes: object) -> str:
    if not isinstance(raw_notes, list):
        return "当前共有 0 条笔记："
    lines = [f"当前共有 {len(raw_notes)} 条笔记："]
    for raw_note in raw_notes:
        if not isinstance(raw_note, Mapping):
            continue
        note_id = str(raw_note.get("note_id") or "")
        title = str(raw_note.get("title") or "")
        created_at = _format_note_datetime(str(raw_note.get("created_at") or ""))
        lines.append(f"- {note_id}｜{title}｜{created_at}")
    return "\n".join(lines)


def _format_note_datetime(raw_value: str) -> str:
    try:
        current = datetime.fromisoformat(raw_value)
    except ValueError:
        return raw_value
    return f"{current.year}年{current.month}月{current.day}日 {current.hour:02d}:{current.minute:02d}"


def _preview_text(value: str, *, max_chars: int = 80) -> str:
    text = " ".join(str(value).split())
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}..."
