from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QStandardPaths

from app.agent.notes.models import AgentNote, AgentNoteSummary


MAX_NOTE_TITLE_CHARS = 80
MAX_NOTE_CONTENT_CHARS = 2000
MAX_NOTE_COUNT = 100
MAX_NOTE_STORE_BYTES = 1_000_000
NOTES_FILE_NAME = "notes.json"


class AgentNoteStoreError(Exception):
    def __init__(self, error_code: str) -> None:
        super().__init__(error_code)
        self.error_code = error_code


class AgentNoteStore:
    def create(self, *, content: str, title: str | None = None) -> AgentNote:
        raise NotImplementedError

    def list_summaries(self) -> list[AgentNoteSummary]:
        raise NotImplementedError

    def read(self, note_id: str) -> AgentNote:
        raise NotImplementedError


class JsonAgentNoteStore(AgentNoteStore):
    def __init__(
        self,
        base_dir: Path | str | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
        uuid_factory: Callable[[], uuid.UUID | str] | None = None,
    ) -> None:
        self._base_dir = (
            Path(base_dir) if base_dir is not None else default_agent_notes_dir()
        )
        self._clock = clock or datetime.now
        self._uuid_factory = uuid_factory or uuid.uuid4

    def create(self, *, content: str, title: str | None = None) -> AgentNote:
        clean_content = _sanitize_content(content)
        if not clean_content:
            raise AgentNoteStoreError("agent_note_content_empty")
        if len(clean_content) > MAX_NOTE_CONTENT_CHARS:
            raise AgentNoteStoreError("agent_note_content_too_long")
        notes = self._load_notes()
        if len(notes) >= MAX_NOTE_COUNT:
            raise AgentNoteStoreError("agent_note_limit_reached")
        now = self._clock()
        note = AgentNote(
            note_id=self._new_note_id(),
            title=_derive_title(title or clean_content),
            content=clean_content,
            created_at=now,
            updated_at=now,
        )
        notes.append(note)
        self._save_notes(notes)
        return note

    def list_summaries(self) -> list[AgentNoteSummary]:
        notes = self._load_notes()
        return [
            AgentNoteSummary(
                note_id=note.note_id,
                title=note.title,
                created_at=note.created_at,
                safe_summary=_derive_summary(note.content),
            )
            for note in sorted(notes, key=lambda item: item.created_at, reverse=True)
        ]

    def read(self, note_id: str) -> AgentNote:
        canonical_id = _canonical_uuid(note_id)
        if not canonical_id:
            raise AgentNoteStoreError("agent_note_not_found")
        for note in self._load_notes():
            if note.note_id == canonical_id:
                return note
        raise AgentNoteStoreError("agent_note_not_found")

    def _new_note_id(self) -> str:
        return _canonical_uuid(str(self._uuid_factory())) or str(uuid.uuid4())

    @property
    def _notes_file(self) -> Path:
        return self._base_dir / NOTES_FILE_NAME

    def _ensure_base_dir(self) -> None:
        try:
            if self._base_dir.exists() and self._base_dir.is_symlink():
                raise OSError("note store directory must not be a symlink")
            self._base_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise AgentNoteStoreError("agent_note_store_failed") from error

    def _load_notes(self) -> list[AgentNote]:
        self._ensure_base_dir()
        notes_file = self._notes_file
        if notes_file.exists() and notes_file.is_symlink():
            raise AgentNoteStoreError("agent_note_store_failed")
        if not notes_file.exists():
            return []
        try:
            data = json.loads(notes_file.read_text(encoding="utf-8"))
            raw_notes = data.get("notes", []) if isinstance(data, dict) else []
            return [_note_from_dict(item) for item in raw_notes if isinstance(item, dict)]
        except (OSError, ValueError, TypeError) as error:
            raise AgentNoteStoreError("agent_note_store_failed") from error

    def _save_notes(self, notes: list[AgentNote]) -> None:
        self._ensure_base_dir()
        payload = {
            "version": 1,
            "notes": [note.to_safe_dict() for note in notes],
        }
        raw_json = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
        if len(raw_json.encode("utf-8")) > MAX_NOTE_STORE_BYTES:
            raise AgentNoteStoreError("agent_note_store_failed")
        temp_file = self._base_dir / f".{NOTES_FILE_NAME}.tmp"
        try:
            temp_file.write_text(raw_json, encoding="utf-8")
            self._replace_file(temp_file, self._notes_file)
        except OSError as error:
            try:
                temp_file.unlink(missing_ok=True)
            except OSError:
                pass
            raise AgentNoteStoreError("agent_note_store_failed") from error

    def _replace_file(self, source: Path, target: Path) -> None:
        os.replace(source, target)


def default_agent_notes_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if not base:
        base = str(Path.home() / "AppData" / "Local" / "DesktopPetAgent")
    root = Path(base)
    if root.name != "DesktopPetAgent":
        root = root / "DesktopPetAgent"
    return root / "agent-notes"


def _note_from_dict(data: dict[str, Any]) -> AgentNote:
    note_id = _canonical_uuid(str(data.get("note_id") or ""))
    if not note_id:
        raise ValueError("invalid note id")
    return AgentNote(
        note_id=note_id,
        title=_derive_title(str(data.get("title") or "")),
        content=_sanitize_content(str(data.get("content") or "")),
        created_at=_parse_datetime(str(data.get("created_at") or "")),
        updated_at=_parse_datetime(str(data.get("updated_at") or "")),
    )


def _parse_datetime(raw_value: str) -> datetime:
    try:
        return datetime.fromisoformat(raw_value)
    except ValueError:
        return datetime(1970, 1, 1)


def _canonical_uuid(raw_value: str) -> str:
    try:
        return str(uuid.UUID(raw_value))
    except (ValueError, TypeError, AttributeError):
        return ""


def _sanitize_content(value: str) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return "".join(
        character if character == "\n" or ord(character) >= 32 else " "
        for character in text
    ).strip()


def _derive_title(value: str) -> str:
    for line in _sanitize_content(value).splitlines():
        title = " ".join(line.split())
        if title:
            return title[:MAX_NOTE_TITLE_CHARS]
    return "未命名笔记"


def _derive_summary(value: str) -> str:
    return _derive_title(value)
