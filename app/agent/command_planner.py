from __future__ import annotations

import re

from app.agent.contracts import AgentPlanner
from app.agent.models import AgentPlan, AgentRequest, ToolCall
from app.agent.state import ToolRisk


MIN_REMINDER_DELAY_SECONDS = 10
MAX_REMINDER_DELAY_SECONDS = 365 * 24 * 60 * 60
CHAINED_SLASH_COMMAND_PATTERN = re.compile(
    r"(?:^|\s)/(?:note|notes|task|tasks|remind|reminders|status|today|help|calc|time|tools)(?=\s|$)",
    re.IGNORECASE,
)


class CommandAgentPlanner(AgentPlanner):
    def __init__(self, *, max_command_length: int = 240) -> None:
        self.max_command_length = max_command_length

    def plan(self, request: AgentRequest) -> AgentPlan:
        command = request.prompt.strip() if isinstance(request.prompt, str) else ""
        if not command:
            return self._error(
                "agent_command_empty",
                "Agent command is empty.",
            )
        if len(command) > self.max_command_length:
            return self._error(
                "agent_command_too_long",
                "Agent command is too long.",
            )
        if not command.startswith("/"):
            return self._error(
                "agent_command_unknown",
                "Agent commands must start with '/'.",
            )

        head, _, tail = command.partition(" ")
        normalized = head.lower()
        if tail and _has_chained_slash_command(tail):
            return self._error(
                "agent_command_chained_not_supported",
                "Only one Agent command can be executed at a time.",
            )
        if normalized == "/calc":
            expression = tail.strip()
            if not expression:
                return self._error(
                    "agent_command_empty",
                    "Calculator command needs an expression.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="calculator",
                        arguments={"expression": expression},
                        risk=ToolRisk.READ_ONLY,
                        user_confirmation_required=False,
                    )
                ]
            )
        if normalized == "/time":
            return self._single_read_only_call("current_time")
        if normalized in {"/tools", "/help"}:
            return self._single_read_only_call("list_capabilities")
        if normalized == "/status":
            return self._single_read_only_call("agent_status")
        if normalized == "/today":
            return self._single_read_only_call("today_overview")
        if normalized == "/notes":
            return self._single_read_only_call("list_notes")
        if normalized == "/reminders":
            return self._single_read_only_call("list_reminders")
        if normalized == "/tasks":
            return self._single_read_only_call("list_tasks")
        if normalized == "/note":
            subcommand, _, value = tail.strip().partition(" ")
            if subcommand.lower() == "add":
                content = value.strip()
                if not content:
                    return self._error(
                        "agent_note_content_empty",
                        "Note content is empty.",
                    )
                return AgentPlan(
                    tool_calls=[
                        ToolCall(
                            call_id="command-1",
                            tool_name="create_note",
                            arguments={"content": content},
                            risk=ToolRisk.LOCAL_SIDE_EFFECT,
                            user_confirmation_required=True,
                        )
                    ]
                )
            if subcommand.lower() == "show":
                note_id = value.strip()
                if not note_id:
                    return self._error(
                        "agent_note_not_found",
                        "Note id is missing.",
                    )
                return AgentPlan(
                    tool_calls=[
                        ToolCall(
                            call_id="command-1",
                            tool_name="read_note",
                            arguments={"note_id": note_id},
                            risk=ToolRisk.READ_ONLY,
                            user_confirmation_required=False,
                        )
                    ]
                )
        if normalized == "/remind":
            return self._plan_reminder_command(tail)
        if normalized == "/task":
            return self._plan_task_command(tail)
        return self._error(
            "agent_command_unknown",
            f"Unknown Agent command: {head}",
        )

    def _plan_task_command(self, tail: str) -> AgentPlan:
        subcommand, _, value = tail.strip().partition(" ")
        normalized = subcommand.lower()
        if normalized == "help":
            return self._single_read_only_call("task_help")
        if normalized == "add":
            title = value.strip()
            if not title:
                return self._error(
                    "agent_task_title_empty",
                    "Task title is empty.",
                )
            priority = "normal"
            first_word, _, remainder = title.partition(" ")
            if first_word.lower() in {"low", "normal", "high"}:
                priority = first_word.lower()
                title = remainder.strip()
            if not title:
                return self._error(
                    "agent_task_title_empty",
                    "Task title is empty.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="create_task",
                        arguments={"title": title, "priority": priority},
                        risk=ToolRisk.LOCAL_SIDE_EFFECT,
                        user_confirmation_required=True,
                    )
                ]
            )
        if normalized == "show":
            task_id = value.strip()
            if not task_id:
                return self._error(
                    "agent_task_not_found",
                    "Task id is missing.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="read_task",
                        arguments={"task_id": task_id},
                        risk=ToolRisk.READ_ONLY,
                        user_confirmation_required=False,
                    )
                ]
            )
        if normalized == "done":
            task_id = value.strip()
            if not task_id:
                return self._error(
                    "agent_task_not_found",
                    "Task id is missing.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="complete_task",
                        arguments={"task_id": task_id},
                        risk=ToolRisk.LOCAL_SIDE_EFFECT,
                        user_confirmation_required=True,
                    )
                ]
            )
        return self._error(
            "agent_command_unknown",
            "Unknown task command.",
        )

    def _plan_reminder_command(self, tail: str) -> AgentPlan:
        first, _, remainder = tail.strip().partition(" ")
        if not first:
            return self._error(
                "agent_reminder_duration_invalid",
                "Reminder duration is invalid.",
            )
        if first.lower() == "help":
            return self._single_read_only_call("reminder_help")
        if first.lower() == "cancel":
            reminder_id = remainder.strip()
            if not reminder_id:
                return self._error(
                    "agent_reminder_not_found",
                    "Reminder id is missing.",
                )
            return AgentPlan(
                tool_calls=[
                    ToolCall(
                        call_id="command-1",
                        tool_name="cancel_reminder",
                        arguments={"reminder_id": reminder_id},
                        risk=ToolRisk.LOCAL_SIDE_EFFECT,
                        user_confirmation_required=True,
                    )
                ]
            )
        delay_seconds = _parse_reminder_duration(first)
        if delay_seconds is None:
            return self._error(
                "agent_reminder_duration_invalid",
                "Reminder duration is invalid.",
            )
        if delay_seconds < MIN_REMINDER_DELAY_SECONDS:
            return self._error(
                "agent_reminder_duration_too_short",
                "Reminder duration is too short.",
            )
        if delay_seconds > MAX_REMINDER_DELAY_SECONDS:
            return self._error(
                "agent_reminder_duration_too_long",
                "Reminder duration is too long.",
            )
        message = remainder.strip()
        if not message:
            return self._error(
                "agent_reminder_message_empty",
                "Reminder message is empty.",
            )
        return AgentPlan(
            tool_calls=[
                ToolCall(
                    call_id="command-1",
                    tool_name="create_reminder",
                    arguments={
                        "duration_text": first,
                        "delay_seconds": delay_seconds,
                        "message": message,
                    },
                    risk=ToolRisk.LOCAL_SIDE_EFFECT,
                    user_confirmation_required=True,
                )
            ]
        )

    def _single_read_only_call(self, tool_name: str) -> AgentPlan:
        return AgentPlan(
            tool_calls=[
                ToolCall(
                    call_id="command-1",
                    tool_name=tool_name,
                    arguments={},
                    risk=ToolRisk.READ_ONLY,
                    user_confirmation_required=False,
                )
            ]
        )

    def _error(self, error_code: str, summary: str) -> AgentPlan:
        return AgentPlan(error_code=error_code, safe_summary=summary)


def _parse_reminder_duration(raw_value: str) -> int | None:
    if len(raw_value) < 2:
        return None
    unit = raw_value[-1].lower()
    amount_text = raw_value[:-1]
    if unit not in {"s", "m", "h", "d"}:
        return None
    if not amount_text.isdigit():
        return None
    amount = int(amount_text)
    if amount <= 0:
        return None
    multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    return amount * multipliers[unit]


def _has_chained_slash_command(text: str) -> bool:
    return CHAINED_SLASH_COMMAND_PATTERN.search(text) is not None
