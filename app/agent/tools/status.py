from __future__ import annotations

from collections.abc import Mapping

from ai.agent_planner_config import AgentPlannerConfig
from app.agent.contracts import AgentTool
from app.agent.models import ToolCall, ToolResult
from app.agent.notes.models import AgentNoteSummary
from app.agent.notes.store import AgentNoteStore
from app.agent.registry import ToolRegistry
from app.agent.reminders.models import AgentReminderSummary, ReminderStatus
from app.agent.reminders.store import AgentReminderStore
from app.agent.state import ToolRisk


class AgentStatusTool(AgentTool):
    name = "agent_status"
    description = "Show a safe read-only Agent workspace overview."
    risk = ToolRisk.READ_ONLY
    timeout_seconds = 1.0
    argument_schema: Mapping[str, type] = {}

    def __init__(
        self,
        *,
        registry: ToolRegistry,
        note_store: AgentNoteStore,
        reminder_store: AgentReminderStore,
        planner_config: AgentPlannerConfig,
        api_key_configured: bool = False,
    ) -> None:
        self._registry = registry
        self._note_store = note_store
        self._reminder_store = reminder_store
        self._planner_config = planner_config
        self._api_key_configured = api_key_configured

    def execute(self, call: ToolCall) -> ToolResult:
        try:
            notes = self._note_store.list_summaries()
            reminders = self._reminder_store.list_summaries()
        except Exception:
            return ToolResult(
                call_id=call.call_id,
                success=False,
                safe_summary="Agent status is unavailable.",
                error_code="agent_status_unavailable",
            )

        pending_reminders = [
            reminder
            for reminder in reminders
            if _reminder_status_value(reminder) == ReminderStatus.SCHEDULED.value
        ]
        data = {
            "operation": "agent_status",
            "capabilities": self._registry.list_capabilities(),
            "capability_groups": _capability_groups(self._registry),
            "note_count": len(notes),
            "pending_reminder_count": len(pending_reminders),
            "recent_notes": [_safe_note(summary) for summary in notes[:3]],
            "pending_reminders": [
                _safe_reminder(summary) for summary in pending_reminders[:3]
            ],
            "planner": _planner_snapshot(
                self._planner_config,
                api_key_configured=self._api_key_configured,
            ),
            "offline_features": [
                "/calc",
                "/time",
                "/tools",
                "/notes",
                "/reminders",
                "/status",
                "/note add",
                "/remind",
                "/remind cancel",
            ],
            "deepseek_features": _deepseek_features(self._planner_config),
            "confirmation_required": [
                "创建本地笔记",
                "创建本地提醒",
                "取消本地提醒",
            ],
        }
        return ToolResult(
            call_id=call.call_id,
            success=True,
            safe_summary="Agent status ready.",
            data=data,
        )


def _safe_note(summary: AgentNoteSummary) -> dict[str, str]:
    return {
        "title": summary.title,
        "created_at": summary.created_at.isoformat(),
    }


def _safe_reminder(summary: AgentReminderSummary) -> dict[str, str]:
    return {
        "message": summary.safe_summary,
        "due_at_utc": summary.due_at_utc.isoformat(),
        "safe_summary": summary.safe_summary,
    }


def _reminder_status_value(summary: AgentReminderSummary) -> str:
    status = summary.status
    return status.value if isinstance(status, ReminderStatus) else str(status)


def _planner_snapshot(
    config: AgentPlannerConfig,
    *,
    api_key_configured: bool,
) -> dict[str, object]:
    return {
        "natural_language_enabled": config.natural_language_enabled,
        "provider": config.provider,
        "model": config.model,
        "api_key_configured": api_key_configured,
        "note_read_tools_enabled": config.note_read_tools_enabled,
        "note_create_enabled": config.note_create_enabled,
    }


def _deepseek_features(config: AgentPlannerConfig) -> list[str]:
    if not config.natural_language_enabled or config.provider != "deepseek":
        return []
    features = ["自然语言计算/查时间/查看能力"]
    if config.note_read_tools_enabled:
        features.append("自然语言查看笔记摘要")
    if config.note_create_enabled:
        features.append("自然语言创建笔记规划")
    return features


def _capability_groups(registry: ToolRegistry) -> list[str]:
    tool_names = {name for name, _tool in registry.iter_tools()}
    groups: list[str] = []
    if "calculator" in tool_names:
        groups.append("计算基础算式")
    if "current_time" in tool_names:
        groups.append("查看当前本地时间")
    if tool_names.intersection({"create_note", "list_notes", "read_note"}):
        groups.append("管理本地笔记")
    if tool_names.intersection(
        {"create_reminder", "list_reminders", "cancel_reminder", "reminder_help"}
    ):
        groups.append("创建和取消本地提醒")
    if "list_capabilities" in tool_names:
        groups.append("查看当前能力列表")
    if "agent_status" in tool_names:
        groups.append("查看工作台概览")
    return groups
