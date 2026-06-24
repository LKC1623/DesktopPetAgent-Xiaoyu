from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PySide6.QtCore import QStandardPaths

from app.agent.reminders.models import (
    AgentReminder,
    AgentReminderSummary,
    ReminderStatus,
)


MAX_REMINDER_MESSAGE_CHARS = 200
MAX_SCHEDULED_REMINDER_COUNT = 100
MAX_REMINDER_STORE_BYTES = 1_000_000
REMINDERS_FILE_NAME = "reminders.json"


class AgentReminderStoreError(Exception):
    def __init__(self, error_code: str) -> None:
        super().__init__(error_code)
        self.error_code = error_code


class AgentReminderStore:
    def create(self, *, message: str, due_at_utc: datetime) -> AgentReminder:
        raise NotImplementedError

    def list_summaries(self) -> list[AgentReminderSummary]:
        raise NotImplementedError

    def list_scheduled(self) -> list[AgentReminder]:
        raise NotImplementedError

    def read(self, reminder_id: str) -> AgentReminder:
        raise NotImplementedError

    def cancel(self, reminder_id: str) -> AgentReminder:
        raise NotImplementedError

    def mark_fired(self, reminder_id: str) -> AgentReminder:
        raise NotImplementedError


class JsonAgentReminderStore(AgentReminderStore):
    def __init__(
        self,
        base_dir: Path | str | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
        uuid_factory: Callable[[], uuid.UUID | str] | None = None,
    ) -> None:
        self._base_dir = (
            Path(base_dir) if base_dir is not None else default_agent_reminders_dir()
        )
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._uuid_factory = uuid_factory or uuid.uuid4

    def create(self, *, message: str, due_at_utc: datetime) -> AgentReminder:
        clean_message = _sanitize_message(message)
        if not clean_message:
            raise AgentReminderStoreError("agent_reminder_message_empty")
        if len(clean_message) > MAX_REMINDER_MESSAGE_CHARS:
            raise AgentReminderStoreError("agent_reminder_message_too_long")
        reminders = self._load_reminders()
        scheduled_count = sum(
            1 for reminder in reminders if reminder.status is ReminderStatus.SCHEDULED
        )
        if scheduled_count >= MAX_SCHEDULED_REMINDER_COUNT:
            raise AgentReminderStoreError("agent_reminder_limit_reached")
        reminder = AgentReminder(
            reminder_id=self._new_reminder_id(),
            message=clean_message,
            created_at_utc=_to_utc(self._clock()),
            due_at_utc=_to_utc(due_at_utc),
            status=ReminderStatus.SCHEDULED,
        )
        reminders.append(reminder)
        self._save_reminders(reminders)
        return reminder

    def list_summaries(self) -> list[AgentReminderSummary]:
        reminders = self._load_reminders()
        return [
            AgentReminderSummary(
                reminder_id=reminder.reminder_id,
                message=reminder.message,
                due_at_utc=reminder.due_at_utc,
                status=reminder.status,
                safe_summary=_summary(reminder.message),
            )
            for reminder in sorted(reminders, key=lambda item: item.due_at_utc)
        ]

    def list_scheduled(self) -> list[AgentReminder]:
        return [
            reminder
            for reminder in sorted(self._load_reminders(), key=lambda item: item.due_at_utc)
            if reminder.status is ReminderStatus.SCHEDULED
        ]

    def read(self, reminder_id: str) -> AgentReminder:
        canonical_id = _canonical_uuid(reminder_id)
        if not canonical_id:
            raise AgentReminderStoreError("agent_reminder_not_found")
        for reminder in self._load_reminders():
            if reminder.reminder_id == canonical_id:
                return reminder
        raise AgentReminderStoreError("agent_reminder_not_found")

    def cancel(self, reminder_id: str) -> AgentReminder:
        return self._update(reminder_id, "cancel")

    def mark_fired(self, reminder_id: str) -> AgentReminder:
        return self._update(reminder_id, "fire")

    def _update(self, reminder_id: str, operation: str) -> AgentReminder:
        canonical_id = _canonical_uuid(reminder_id)
        if not canonical_id:
            raise AgentReminderStoreError("agent_reminder_not_found")
        reminders = self._load_reminders()
        updated: list[AgentReminder] = []
        target: AgentReminder | None = None
        for reminder in reminders:
            if reminder.reminder_id != canonical_id:
                updated.append(reminder)
                continue
            if reminder.status is ReminderStatus.FIRED:
                raise AgentReminderStoreError("agent_reminder_already_fired")
            if reminder.status is ReminderStatus.CANCELLED:
                raise AgentReminderStoreError("agent_reminder_already_cancelled")
            now = _to_utc(self._clock())
            if operation == "cancel":
                target = AgentReminder(
                    reminder_id=reminder.reminder_id,
                    message=reminder.message,
                    created_at_utc=reminder.created_at_utc,
                    due_at_utc=reminder.due_at_utc,
                    status=ReminderStatus.CANCELLED,
                    fired_at_utc=None,
                    cancelled_at_utc=now,
                )
            else:
                target = AgentReminder(
                    reminder_id=reminder.reminder_id,
                    message=reminder.message,
                    created_at_utc=reminder.created_at_utc,
                    due_at_utc=reminder.due_at_utc,
                    status=ReminderStatus.FIRED,
                    fired_at_utc=now,
                    cancelled_at_utc=None,
                )
            updated.append(target)
        if target is None:
            raise AgentReminderStoreError("agent_reminder_not_found")
        self._save_reminders(updated)
        return target

    def _new_reminder_id(self) -> str:
        return _canonical_uuid(str(self._uuid_factory())) or str(uuid.uuid4())

    @property
    def _reminders_file(self) -> Path:
        return self._base_dir / REMINDERS_FILE_NAME

    def _ensure_base_dir(self) -> None:
        try:
            if self._base_dir.exists() and self._base_dir.is_symlink():
                raise OSError("reminder store directory must not be a symlink")
            self._base_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise AgentReminderStoreError("agent_reminder_store_failed") from error

    def _load_reminders(self) -> list[AgentReminder]:
        self._ensure_base_dir()
        reminders_file = self._reminders_file
        if reminders_file.exists() and reminders_file.is_symlink():
            raise AgentReminderStoreError("agent_reminder_store_failed")
        if not reminders_file.exists():
            return []
        try:
            data = json.loads(reminders_file.read_text(encoding="utf-8"))
            raw_reminders = data.get("reminders", []) if isinstance(data, dict) else []
            return [
                _reminder_from_dict(item)
                for item in raw_reminders
                if isinstance(item, dict)
            ]
        except (OSError, ValueError, TypeError) as error:
            raise AgentReminderStoreError("agent_reminder_store_failed") from error

    def _save_reminders(self, reminders: list[AgentReminder]) -> None:
        self._ensure_base_dir()
        payload = {
            "version": 1,
            "reminders": [reminder.to_safe_dict() for reminder in reminders],
        }
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        if len(raw_json.encode("utf-8")) > MAX_REMINDER_STORE_BYTES:
            raise AgentReminderStoreError("agent_reminder_store_failed")
        temp_file = self._base_dir / f".{REMINDERS_FILE_NAME}.tmp"
        try:
            temp_file.write_text(raw_json, encoding="utf-8")
            self._replace_file(temp_file, self._reminders_file)
        except OSError as error:
            try:
                temp_file.unlink(missing_ok=True)
            except OSError:
                pass
            raise AgentReminderStoreError("agent_reminder_store_failed") from error

    def _replace_file(self, source: Path, target: Path) -> None:
        os.replace(source, target)


def default_agent_reminders_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if not base:
        base = str(Path.home() / "AppData" / "Local" / "DesktopPetAgent")
    root = Path(base)
    if root.name != "DesktopPetAgent":
        root = root / "DesktopPetAgent"
    return root / "agent-reminders"


def _reminder_from_dict(data: dict[str, Any]) -> AgentReminder:
    reminder_id = _canonical_uuid(str(data.get("reminder_id") or ""))
    if not reminder_id:
        raise ValueError("invalid reminder id")
    return AgentReminder(
        reminder_id=reminder_id,
        message=_sanitize_message(str(data.get("message") or "")),
        created_at_utc=_parse_datetime(str(data.get("created_at_utc") or "")),
        due_at_utc=_parse_datetime(str(data.get("due_at_utc") or "")),
        status=ReminderStatus(str(data.get("status") or ReminderStatus.SCHEDULED.value)),
        fired_at_utc=_parse_optional_datetime(str(data.get("fired_at_utc") or "")),
        cancelled_at_utc=_parse_optional_datetime(str(data.get("cancelled_at_utc") or "")),
    )


def _parse_optional_datetime(raw_value: str) -> datetime | None:
    return _parse_datetime(raw_value) if raw_value else None


def _parse_datetime(raw_value: str) -> datetime:
    try:
        return _to_utc(datetime.fromisoformat(raw_value))
    except ValueError:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _canonical_uuid(raw_value: str) -> str:
    try:
        return str(uuid.UUID(raw_value))
    except (ValueError, TypeError, AttributeError):
        return ""


def _sanitize_message(value: str) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return " ".join(
        "".join(character if ord(character) >= 32 else " " for character in text).split()
    )


def _summary(value: str) -> str:
    return _sanitize_message(value)[:MAX_REMINDER_MESSAGE_CHARS]
