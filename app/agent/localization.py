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
    PLACEHOLDER = "输入 /help 查看可用命令；一次只输入一条命令"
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
    "agent_command_chained_not_supported": (
        "一次只能执行一条命令。请先提交当前命令，再单独输入 /notes、/tasks 或 /reminders。"
    ),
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
    "agent_reminder_duration_invalid": "提醒时间格式不正确，请使用 10m、2h 或 1d 这样的格式。",
    "agent_reminder_duration_too_short": "提醒时间不能少于 10 秒。",
    "agent_reminder_duration_too_long": "提醒时间不能超过 365 天。",
    "agent_reminder_message_empty": "提醒内容不能为空。",
    "agent_reminder_message_too_long": "提醒内容过长。",
    "agent_reminder_limit_reached": "待处理提醒数量已达到上限。",
    "agent_reminder_not_found": "没有找到这条提醒。",
    "agent_reminder_already_fired": "这条提醒已经触发。",
    "agent_reminder_already_cancelled": "这条提醒已经取消。",
    "agent_reminder_store_failed": "提醒保存失败，原有数据未受影响。",
    "agent_reminder_natural_language_disabled": (
        "自然语言提醒尚未启用。请使用 `/remind 10m 提醒内容`。"
    ),
    "agent_status_unavailable": "暂时无法生成工作台概览，原有数据未受影响。",
    "agent_today_unavailable": "暂时无法生成今日概览，原有数据未受影响。",
    "agent_task_title_empty": "待办标题不能为空。",
    "agent_task_title_too_long": "待办标题过长。",
    "agent_task_notes_too_long": "待办备注过长。",
    "agent_task_priority_invalid": "优先级不正确，请使用 low、normal 或 high。",
    "agent_task_limit_reached": "未完成待办数量已达到上限。",
    "agent_task_not_found": "没有找到这条待办。",
    "agent_task_already_completed": "这条待办已经完成。",
    "agent_task_store_failed": "待办保存失败，原有数据未受影响。",
    "agent_task_natural_language_disabled": (
        "自然语言待办功能尚未启用。请使用 `/task add 待办内容`。"
    ),
}


TOOL_NAMES = {
    "calculator": "计算器",
    "current_time": "当前时间",
    "list_capabilities": "能力列表",
    "create_note": "创建本地笔记",
    "list_notes": "本地笔记列表",
    "read_note": "读取本地笔记",
    "create_reminder": "创建本地提醒",
    "list_reminders": "本地提醒列表",
    "cancel_reminder": "取消本地提醒",
    "reminder_help": "提醒帮助",
    "agent_status": "工作台概览",
    "today_overview": "今日概览",
    "create_task": "创建本地待办",
    "list_tasks": "本地待办列表",
    "read_task": "读取本地待办",
    "complete_task": "完成本地待办",
    "task_help": "待办帮助",
}


TOOL_DESCRIPTIONS = {
    "calculator": "计算基础算式",
    "current_time": "查看当前本地时间",
    "list_capabilities": "列出当前可用能力",
    "create_note": "保存一条本地笔记",
    "list_notes": "列出本地笔记",
    "read_note": "读取一条本地笔记",
    "create_reminder": "创建一条本地提醒",
    "list_reminders": "列出本地提醒",
    "cancel_reminder": "取消一条本地提醒",
    "reminder_help": "查看提醒命令帮助",
    "agent_status": "查看安全工作台概览",
    "today_overview": "查看今日安全概览",
    "create_task": "创建一条本地待办",
    "list_tasks": "列出未完成待办",
    "read_task": "读取一条本地待办",
    "complete_task": "完成一条本地待办",
    "task_help": "查看待办命令帮助",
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
            "/status",
            "/today",
            "/note add <内容>",
            "/notes",
            "/note show <note_id>",
            "/task add <内容>",
            "/tasks",
            "/task show <task_id>",
            "/task done <task_id>",
            "/remind 10m <内容>",
            "/reminders",
            "/remind cancel <reminder_id>",
            "/help",
            "",
            "提示：",
            "一次只输入一条命令。创建后请先用 /notes、/tasks 或 /reminders 查看 ID，再用 show/done/cancel 命令操作。",
        ]
    )


def format_tool_result(result: ToolResult) -> str:
    if not result.success:
        return localize_agent_error(result.error_code)
    if result.call_id and result.data:
        if result.data.get("operation") == "agent_status":
            return _format_agent_status(result.data)
        if result.data.get("operation") == "today_overview":
            return _format_today_overview(result.data)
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
        if "reminder" in result.data:
            return _format_reminder(
                str(result.data.get("operation") or ""),
                result.data["reminder"],
                str(result.data.get("duration_text") or ""),
            )
        if "reminders" in result.data:
            return _format_reminders(result.data["reminders"])
        if result.data.get("operation") == "reminder_help":
            return "\n".join(
                [
                    "提醒命令：",
                    "/remind 10m 休息一下",
                    "/reminders",
                    "/remind cancel <reminder_id>",
                ]
            )
        if "task" in result.data:
            return _format_task(str(result.data.get("operation") or ""), result.data["task"])
        if "tasks" in result.data:
            return _format_tasks(result.data["tasks"])
        if result.data.get("operation") == "task_help":
            return "\n".join(
                [
                    "待办命令：",
                    "/task add 复习概率论第二章",
                    "/task add high 完成 Agent Phase 8",
                    "/tasks",
                    "/task show <task_id>",
                    "/task done <task_id>",
                ]
            )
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
    if call.tool_name == "create_reminder":
        message = str(call.arguments.get("message") or "")
        duration_text = str(call.arguments.get("duration_text") or "")
        return "\n".join(
            [
                "准备创建一条本地提醒",
                f"提醒内容：{_preview_text(message)}",
                f"触发时间：{_format_duration_text(duration_text)}后",
                "风险：会在本机保存提醒",
            ]
        )
    if call.tool_name == "cancel_reminder":
        return "\n".join(
            [
                "准备取消本地提醒",
                f"提醒 ID：{str(call.arguments.get('reminder_id') or '')}",
                "内容预览：待取消提醒",
            ]
        )
    if call.tool_name == "create_task":
        title = str(call.arguments.get("title") or "").strip()
        priority = str(call.arguments.get("priority") or "normal")
        return "\n".join(
            [
                "准备创建一条本地待办",
                f"标题：{_preview_text(title)}",
                f"优先级：{_format_task_priority(priority)}",
                "风险：会在本机保存待办",
            ]
        )
    if call.tool_name == "complete_task":
        return "\n".join(
            [
                "准备完成一条待办",
                f"任务 ID：{str(call.arguments.get('task_id') or '')}",
                "标题：待完成待办",
            ]
        )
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


def _format_reminder(operation: str, raw_reminder: object, duration_text: str) -> str:
    if operation == "cancel_reminder":
        return "提醒已取消。"
    if operation == "create_reminder":
        return f"提醒已创建：将在 {_format_duration_text(duration_text)}后提醒你。"
    return "提醒已创建。"


def _format_reminders(raw_reminders: object) -> str:
    if not isinstance(raw_reminders, list):
        return "当前共有 0 条待处理提醒："
    lines = [f"当前共有 {len(raw_reminders)} 条待处理提醒："]
    for raw_reminder in raw_reminders:
        if not isinstance(raw_reminder, Mapping):
            continue
        reminder_id = str(raw_reminder.get("reminder_id") or "")
        message = str(raw_reminder.get("message") or "")
        due_at = _format_note_datetime(str(raw_reminder.get("due_at_utc") or ""))
        lines.append(f"- {reminder_id}｜{message}｜{due_at}")
    return "\n".join(lines)


def _format_task(operation: str, raw_task: object) -> str:
    if not isinstance(raw_task, Mapping):
        return "待办已创建。"
    if operation == "complete_task":
        return "待办已完成。"
    if operation == "read_task":
        notes = str(raw_task.get("notes") or "").strip()
        lines = [
            f"待办：{str(raw_task.get('title') or '')}",
            f"优先级：{_format_task_priority(str(raw_task.get('priority') or 'normal'))}",
            f"状态：{_format_task_status(str(raw_task.get('status') or 'open'))}",
            f"创建时间：{_format_note_datetime(str(raw_task.get('created_at_utc') or ''))}",
        ]
        if notes:
            lines.append(f"备注：{notes}")
        return "\n".join(lines)
    return "待办已创建。"


def _format_today_overview(data: Mapping[str, object]) -> str:
    lines = ["今日概览", "", "待办："]
    tasks = _mapping_list(data.get("tasks"))
    if tasks:
        for task in tasks:
            priority = _format_task_priority(str(task.get("priority") or "normal"))
            title = _preview_text(str(task.get("title") or ""), max_chars=40)
            lines.append(f"- {priority}｜{title}")
    else:
        lines.append("- 暂无")

    lines.extend(["", "今天的提醒："])
    today_reminders = _mapping_list(data.get("today_reminders"))
    if today_reminders:
        for reminder in today_reminders:
            lines.append(
                f"- {_format_time_only(str(reminder.get('due_at_utc') or ''))}｜"
                f"{_preview_text(str(reminder.get('message') or ''), max_chars=40)}"
            )
    else:
        lines.append("- 暂无")

    lines.extend(["", "已过期提醒："])
    overdue_reminders = _mapping_list(data.get("overdue_reminders"))
    if overdue_reminders:
        for reminder in overdue_reminders:
            lines.append(
                f"- {_format_time_only(str(reminder.get('due_at_utc') or ''))}｜"
                f"{_preview_text(str(reminder.get('message') or ''), max_chars=40)}"
            )
    else:
        lines.append("- 暂无")

    lines.extend(["", "最近笔记："])
    recent_notes = _mapping_list(data.get("recent_notes"))
    if recent_notes:
        for note in recent_notes:
            title = _preview_text(str(note.get("title") or ""), max_chars=40)
            created_at = _format_today_note_datetime(str(note.get("created_at") or ""))
            lines.append(f"- {title}｜{created_at}")
    else:
        lines.append("- 暂无")

    lines.extend(["", "建议：", _today_suggestion(tasks)])
    return "\n".join(lines)


def _format_tasks(raw_tasks: object) -> str:
    if not isinstance(raw_tasks, list):
        return "当前共有 0 条未完成待办："
    lines = [f"当前共有 {len(raw_tasks)} 条未完成待办："]
    for raw_task in raw_tasks:
        if not isinstance(raw_task, Mapping):
            continue
        task_id = str(raw_task.get("task_id") or "")
        title = str(raw_task.get("title") or "")
        priority = _format_task_priority(str(raw_task.get("priority") or "normal"))
        created_at = _format_note_datetime(str(raw_task.get("created_at_utc") or ""))
        lines.append(f"- {task_id}｜{priority}｜{title}｜{created_at}")
    return "\n".join(lines)


def _format_agent_status(data: Mapping[str, object]) -> str:
    lines = ["小雨 Agent 状态", "", "当前能力："]
    for capability in _string_list(data.get("capability_groups")):
        lines.append(f"- {capability}")
    if lines[-1] == "当前能力：":
        lines.append("- 暂无可用能力")

    lines.extend(
        [
            "",
            "本地数据：",
            f"- 笔记：{_int_value(data.get('note_count'))} 条",
            f"- 待处理提醒：{_int_value(data.get('pending_reminder_count'))} 条",
            f"- 待办：{_int_value(data.get('open_task_count'))} 条",
            "",
            "最近笔记：",
        ]
    )
    recent_notes = _mapping_list(data.get("recent_notes"))
    if recent_notes:
        for note in recent_notes:
            title = str(note.get("title") or "未命名笔记")
            created_at = _format_note_datetime(str(note.get("created_at") or ""))
            lines.append(f"- {_preview_text(title, max_chars=40)}｜{created_at}")
    else:
        lines.append("- 暂无")

    lines.extend(["", "待处理提醒："])
    pending_reminders = _mapping_list(data.get("pending_reminders"))
    if pending_reminders:
        for reminder in pending_reminders:
            message = str(reminder.get("message") or reminder.get("safe_summary") or "")
            due_at = _format_note_datetime(str(reminder.get("due_at_utc") or ""))
            lines.append(f"- {_preview_text(message, max_chars=40)}｜{due_at}")
    else:
        lines.append("- 暂无")

    lines.extend(["", "最近待办："])
    recent_tasks = _mapping_list(data.get("recent_tasks"))
    if recent_tasks:
        for task in recent_tasks:
            title = str(task.get("title") or "")
            priority = _format_task_priority(str(task.get("priority") or "normal"))
            created_at = _format_note_datetime(str(task.get("created_at_utc") or ""))
            lines.append(f"- {priority}｜{_preview_text(title, max_chars=40)}｜{created_at}")
    else:
        lines.append("- 暂无")

    planner = data.get("planner") if isinstance(data.get("planner"), Mapping) else {}
    natural_enabled = bool(planner.get("natural_language_enabled")) if planner else False
    provider = str(planner.get("provider") or "command") if planner else "command"
    model = str(planner.get("model") or "默认") if planner else "默认"
    key_text = "已配置" if bool(planner.get("api_key_configured")) else "未配置"
    status_text = "Enabled" if natural_enabled else "Disabled"
    provider_text = "DeepSeek" if provider == "deepseek" else provider
    lines.extend(
        [
            "",
            "自然语言 Planner：",
            f"- Natural language：{status_text}",
            f"- Provider：{provider_text}",
            f"- Model：{model}",
            f"- API Key：{key_text}",
            "",
            "安全状态：",
            "- /calc、/time、/tools、/notes、/reminders、/tasks、/status：完全离线",
            "- /note add、/remind、/remind cancel、/task add、/task done：完全离线，但需要“确认一次”",
        ]
    )
    deepseek_features = _string_list(data.get("deepseek_features"))
    if deepseek_features:
        joined = "、".join(deepseek_features)
        lines.append(f"- {joined}：会发送当前这一条请求到 DeepSeek")
    else:
        lines.append("- 自然语言规划：未启用，不会发送到 DeepSeek")
    confirmation_required = _string_list(data.get("confirmation_required"))
    if confirmation_required:
        lines.append(f"- {'、'.join(confirmation_required)}：需要“确认一次”")
    return "\n".join(lines)


def _format_note_datetime(raw_value: str) -> str:
    try:
        current = datetime.fromisoformat(raw_value)
    except ValueError:
        return raw_value
    return f"{current.year}年{current.month}月{current.day}日 {current.hour:02d}:{current.minute:02d}"


def _format_task_priority(raw_value: str) -> str:
    return {
        "low": "低",
        "normal": "普通",
        "high": "高",
    }.get(raw_value, "普通")


def _format_task_status(raw_value: str) -> str:
    return {
        "open": "未完成",
        "completed": "已完成",
    }.get(raw_value, "未完成")


def _format_time_only(raw_value: str) -> str:
    try:
        current = datetime.fromisoformat(raw_value)
    except ValueError:
        return raw_value
    return f"{current.hour:02d}:{current.minute:02d}"


def _format_today_note_datetime(raw_value: str) -> str:
    try:
        current = datetime.fromisoformat(raw_value)
    except ValueError:
        return raw_value
    return f"今天 {current.hour:02d}:{current.minute:02d}"


def _today_suggestion(tasks: list[Mapping[str, object]]) -> str:
    if any(str(task.get("priority") or "") == "high" for task in tasks):
        return "今天优先完成高优先级待办。"
    if tasks:
        return "今天可以先完成一条最容易推进的待办。"
    return "今天暂无待办，可以回顾最近笔记。"


def _int_value(value: object) -> int:
    return value if isinstance(value, int) else 0


def _mapping_list(value: object) -> list[Mapping[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]


def _preview_text(value: str, *, max_chars: int = 80) -> str:
    text = " ".join(str(value).split())
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}..."


def _format_duration_text(raw_value: str) -> str:
    if not raw_value:
        return "指定时间"
    unit = raw_value[-1].lower()
    amount = raw_value[:-1]
    names = {"s": "秒", "m": "分钟", "h": "小时", "d": "天"}
    return f"{amount} {names.get(unit, '秒')}"
