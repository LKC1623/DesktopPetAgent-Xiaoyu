from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PySide6.QtCore import QStandardPaths

from app.agent.tasks.models import (
    AgentTask,
    AgentTaskPriority,
    AgentTaskSummary,
    TaskStatus,
)


MAX_TASK_TITLE_CHARS = 120
MAX_TASK_NOTES_CHARS = 1000
MAX_OPEN_TASK_COUNT = 200
MAX_TASK_STORE_BYTES = 1_000_000
TASKS_FILE_NAME = "tasks.json"


class AgentTaskStoreError(Exception):
    def __init__(self, error_code: str) -> None:
        super().__init__(error_code)
        self.error_code = error_code


class AgentTaskStore:
    def create(
        self,
        *,
        title: str,
        notes: str = "",
        priority: str = "normal",
        due_hint: str = "",
    ) -> AgentTask:
        raise NotImplementedError

    def list_summaries(self, *, include_completed: bool = False) -> list[AgentTaskSummary]:
        raise NotImplementedError

    def read(self, task_id: str) -> AgentTask:
        raise NotImplementedError

    def complete(self, task_id: str) -> AgentTask:
        raise NotImplementedError


class JsonAgentTaskStore(AgentTaskStore):
    def __init__(
        self,
        base_dir: Path | str | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
        uuid_factory: Callable[[], uuid.UUID | str] | None = None,
    ) -> None:
        self._base_dir = (
            Path(base_dir) if base_dir is not None else default_agent_tasks_dir()
        )
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._uuid_factory = uuid_factory or uuid.uuid4

    def create(
        self,
        *,
        title: str,
        notes: str = "",
        priority: str = "normal",
        due_hint: str = "",
    ) -> AgentTask:
        clean_title = _sanitize_title(title)
        if not clean_title:
            raise AgentTaskStoreError("agent_task_title_empty")
        if len(clean_title) > MAX_TASK_TITLE_CHARS:
            raise AgentTaskStoreError("agent_task_title_too_long")
        clean_notes = _sanitize_notes(notes)
        if len(clean_notes) > MAX_TASK_NOTES_CHARS:
            raise AgentTaskStoreError("agent_task_notes_too_long")
        clean_priority = _parse_priority(priority)
        clean_due_hint = _sanitize_title(due_hint)

        tasks = self._load_tasks()
        open_count = sum(1 for task in tasks if task.status is TaskStatus.OPEN)
        if open_count >= MAX_OPEN_TASK_COUNT:
            raise AgentTaskStoreError("agent_task_limit_reached")

        now = _to_utc(self._clock())
        task = AgentTask(
            task_id=self._new_task_id(),
            title=clean_title,
            notes=clean_notes,
            priority=clean_priority,
            status=TaskStatus.OPEN,
            created_at_utc=now,
            updated_at_utc=now,
            due_hint=clean_due_hint,
        )
        tasks.append(task)
        self._save_tasks(tasks)
        return task

    def list_summaries(self, *, include_completed: bool = False) -> list[AgentTaskSummary]:
        tasks = [
            task
            for task in self._load_tasks()
            if include_completed or task.status is TaskStatus.OPEN
        ]
        return [
            AgentTaskSummary(
                task_id=task.task_id,
                title=task.title,
                priority=task.priority,
                status=task.status,
                created_at_utc=task.created_at_utc,
            )
            for task in sorted(tasks, key=lambda item: item.created_at_utc, reverse=True)
        ]

    def read(self, task_id: str) -> AgentTask:
        canonical_id = _canonical_uuid(task_id)
        if not canonical_id:
            raise AgentTaskStoreError("agent_task_not_found")
        for task in self._load_tasks():
            if task.task_id == canonical_id:
                return task
        raise AgentTaskStoreError("agent_task_not_found")

    def complete(self, task_id: str) -> AgentTask:
        canonical_id = _canonical_uuid(task_id)
        if not canonical_id:
            raise AgentTaskStoreError("agent_task_not_found")
        tasks = self._load_tasks()
        updated_tasks: list[AgentTask] = []
        completed_task: AgentTask | None = None
        now = _to_utc(self._clock())
        for task in tasks:
            if task.task_id != canonical_id:
                updated_tasks.append(task)
                continue
            if task.status is TaskStatus.COMPLETED:
                raise AgentTaskStoreError("agent_task_already_completed")
            completed_task = AgentTask(
                task_id=task.task_id,
                title=task.title,
                notes=task.notes,
                priority=task.priority,
                status=TaskStatus.COMPLETED,
                created_at_utc=task.created_at_utc,
                updated_at_utc=now,
                due_hint=task.due_hint,
                completed_at_utc=now,
            )
            updated_tasks.append(completed_task)
        if completed_task is None:
            raise AgentTaskStoreError("agent_task_not_found")
        self._save_tasks(updated_tasks)
        return completed_task

    def _new_task_id(self) -> str:
        return _canonical_uuid(str(self._uuid_factory())) or str(uuid.uuid4())

    @property
    def _tasks_file(self) -> Path:
        return self._base_dir / TASKS_FILE_NAME

    def _ensure_base_dir(self) -> None:
        try:
            if self._base_dir.exists() and self._base_dir.is_symlink():
                raise OSError("task store directory must not be a symlink")
            self._base_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise AgentTaskStoreError("agent_task_store_failed") from error

    def _load_tasks(self) -> list[AgentTask]:
        self._ensure_base_dir()
        tasks_file = self._tasks_file
        if tasks_file.exists() and tasks_file.is_symlink():
            raise AgentTaskStoreError("agent_task_store_failed")
        if not tasks_file.exists():
            return []
        try:
            data = json.loads(tasks_file.read_text(encoding="utf-8"))
            raw_tasks = data.get("tasks", []) if isinstance(data, dict) else []
            return [_task_from_dict(item) for item in raw_tasks if isinstance(item, dict)]
        except (OSError, ValueError, TypeError) as error:
            raise AgentTaskStoreError("agent_task_store_failed") from error

    def _save_tasks(self, tasks: list[AgentTask]) -> None:
        self._ensure_base_dir()
        payload = {
            "version": 1,
            "tasks": [task.to_safe_dict() for task in tasks],
        }
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        if len(raw_json.encode("utf-8")) > MAX_TASK_STORE_BYTES:
            raise AgentTaskStoreError("agent_task_store_failed")
        temp_file = self._base_dir / f".{TASKS_FILE_NAME}.tmp"
        try:
            temp_file.write_text(raw_json, encoding="utf-8")
            self._replace_file(temp_file, self._tasks_file)
        except OSError as error:
            try:
                temp_file.unlink(missing_ok=True)
            except OSError:
                pass
            raise AgentTaskStoreError("agent_task_store_failed") from error

    def _replace_file(self, source: Path, target: Path) -> None:
        os.replace(source, target)


def default_agent_tasks_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if not base:
        base = str(Path.home() / "AppData" / "Local" / "DesktopPetAgent")
    root = Path(base)
    if root.name != "DesktopPetAgent":
        root = root / "DesktopPetAgent"
    return root / "agent-tasks"


def _task_from_dict(data: dict[str, Any]) -> AgentTask:
    task_id = _canonical_uuid(str(data.get("task_id") or ""))
    if not task_id:
        raise ValueError("invalid task id")
    return AgentTask(
        task_id=task_id,
        title=_sanitize_title(str(data.get("title") or "")),
        notes=_sanitize_notes(str(data.get("notes") or "")),
        priority=_parse_priority(str(data.get("priority") or "normal")),
        status=TaskStatus(str(data.get("status") or TaskStatus.OPEN.value)),
        created_at_utc=_parse_datetime(str(data.get("created_at_utc") or "")),
        updated_at_utc=_parse_datetime(str(data.get("updated_at_utc") or "")),
        due_hint=_sanitize_title(str(data.get("due_hint") or "")),
        completed_at_utc=_parse_optional_datetime(
            str(data.get("completed_at_utc") or "")
        ),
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


def _parse_priority(raw_value: str) -> AgentTaskPriority:
    clean_value = str(raw_value or "normal").strip().lower()
    if not clean_value:
        clean_value = "normal"
    try:
        return AgentTaskPriority(clean_value)
    except ValueError as error:
        raise AgentTaskStoreError("agent_task_priority_invalid") from error


def _sanitize_title(value: str) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return " ".join(
        "".join(
            character if character == "\n" or ord(character) >= 32 else " "
            for character in text
        ).split()
    )


def _sanitize_notes(value: str) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(
        " ".join(
            "".join(character if ord(character) >= 32 else " " for character in line)
            .strip()
            .split()
        )
        for line in text.split("\n")
    ).strip()
