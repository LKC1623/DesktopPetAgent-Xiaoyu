from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class ReminderStatus(str, Enum):
    SCHEDULED = "scheduled"
    FIRED = "fired"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class AgentReminder:
    reminder_id: str
    message: str
    created_at_utc: datetime
    due_at_utc: datetime
    status: ReminderStatus
    fired_at_utc: datetime | None = None
    cancelled_at_utc: datetime | None = None

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "reminder_id": self.reminder_id,
            "message": self.message,
            "created_at_utc": _to_utc(self.created_at_utc).isoformat(),
            "due_at_utc": _to_utc(self.due_at_utc).isoformat(),
            "status": self.status.value,
            "fired_at_utc": _optional_iso(self.fired_at_utc),
            "cancelled_at_utc": _optional_iso(self.cancelled_at_utc),
        }


@dataclass(frozen=True, slots=True)
class AgentReminderSummary:
    reminder_id: str
    message: str
    due_at_utc: datetime
    status: ReminderStatus
    safe_summary: str

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "reminder_id": self.reminder_id,
            "message": self.message,
            "due_at_utc": _to_utc(self.due_at_utc).isoformat(),
            "status": self.status.value,
            "safe_summary": self.safe_summary,
        }


def _optional_iso(value: datetime | None) -> str:
    return _to_utc(value).isoformat() if value is not None else ""


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
