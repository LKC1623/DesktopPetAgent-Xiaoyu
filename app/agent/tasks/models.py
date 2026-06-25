from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class AgentTaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class TaskStatus(str, Enum):
    OPEN = "open"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class AgentTask:
    task_id: str
    title: str
    notes: str
    priority: AgentTaskPriority
    status: TaskStatus
    created_at_utc: datetime
    updated_at_utc: datetime
    due_hint: str = ""
    completed_at_utc: datetime | None = None

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "notes": self.notes,
            "priority": self.priority.value,
            "status": self.status.value,
            "created_at_utc": _to_utc(self.created_at_utc).isoformat(),
            "updated_at_utc": _to_utc(self.updated_at_utc).isoformat(),
            "due_hint": self.due_hint,
            "completed_at_utc": _optional_iso(self.completed_at_utc),
        }


@dataclass(frozen=True, slots=True)
class AgentTaskSummary:
    task_id: str
    title: str
    priority: AgentTaskPriority
    status: TaskStatus
    created_at_utc: datetime

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "priority": self.priority.value,
            "status": self.status.value,
            "created_at_utc": _to_utc(self.created_at_utc).isoformat(),
        }


def _optional_iso(value: datetime | None) -> str:
    return _to_utc(value).isoformat() if value is not None else ""


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
