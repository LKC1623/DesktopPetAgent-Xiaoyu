from __future__ import annotations

import json
import logging
import os
import shutil
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Literal

from config import CHAT_HISTORY_PATH

LOGGER = logging.getLogger(__name__)
HISTORY_VERSION = 1
HistoryRole = Literal["user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatHistoryMessage:
    """One validated natural-language message stored on disk."""

    role: HistoryRole
    content: str
    created_at: str


class ChatHistoryManager:
    """Load and atomically persist a bounded local conversation history."""

    def __init__(
        self,
        path: str | Path = CHAT_HISTORY_PATH,
        max_messages: int = 100,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.path = Path(path)
        self.max_messages = max(1, int(max_messages))
        self._clock = clock or (lambda: datetime.now().astimezone())
        self._messages: list[ChatHistoryMessage] = []
        self._loaded = False
        self._damaged_file_needs_backup = False

    def load(self) -> list[ChatHistoryMessage]:
        if not self.path.exists():
            self._messages = []
            self._loaded = True
            return []

        try:
            with self.path.open("r", encoding="utf-8") as history_file:
                payload = json.load(history_file)
        except (OSError, UnicodeError, json.JSONDecodeError):
            self._use_empty_history_after_damage()
            return []

        # The original project shipped an empty JSON list. Accept only that
        # legacy empty value so existing installations start quietly.
        if payload == []:
            self._messages = []
            self._loaded = True
            return []

        if (
            not isinstance(payload, dict)
            or payload.get("version") != HISTORY_VERSION
            or not isinstance(payload.get("messages"), list)
        ):
            self._use_empty_history_after_damage()
            return []

        valid_messages = [
            message
            for item in payload["messages"]
            if (message := self._parse_message(item)) is not None
        ]
        self._messages = valid_messages[-self.max_messages :]
        self._loaded = True
        if len(valid_messages) > self.max_messages:
            self._write()
        return list(self._messages)

    def append_user_message(self, content: str) -> ChatHistoryMessage | None:
        return self._append("user", content)

    def append_assistant_message(self, content: str) -> ChatHistoryMessage | None:
        return self._append("assistant", content)

    def get_recent_messages(self, limit: int = 20) -> list[ChatHistoryMessage]:
        self._ensure_loaded()
        if limit <= 0:
            return []
        return list(self._messages[-limit:])

    def clear(self) -> None:
        self._messages = []
        self._loaded = True
        self._write()

    def _append(
        self,
        role: HistoryRole,
        content: str,
    ) -> ChatHistoryMessage | None:
        if not isinstance(content, str) or not content.strip():
            return None
        self._ensure_loaded()
        created_at = self._clock()
        if created_at.tzinfo is None:
            created_at = created_at.astimezone()
        message = ChatHistoryMessage(
            role=role,
            content=content.strip(),
            created_at=created_at.isoformat(timespec="seconds"),
        )
        self._messages.append(message)
        self._messages = self._messages[-self.max_messages :]
        self._write()
        return message

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    @staticmethod
    def _parse_message(item: object) -> ChatHistoryMessage | None:
        if not isinstance(item, dict):
            return None
        role = item.get("role")
        content = item.get("content")
        created_at = item.get("created_at")
        if role not in ("user", "assistant"):
            return None
        if not isinstance(content, str) or not content.strip():
            return None
        if not isinstance(created_at, str) or not created_at.strip():
            return None
        try:
            datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except ValueError:
            return None
        return ChatHistoryMessage(
            role=role,
            content=content.strip(),
            created_at=created_at,
        )

    def _use_empty_history_after_damage(self) -> None:
        LOGGER.warning("Chat history is invalid; starting with empty history.")
        self._messages = []
        self._loaded = True
        self._damaged_file_needs_backup = True

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._preserve_damaged_file_before_overwrite()
        temporary_path = self.path.with_suffix(self.path.suffix + ".tmp")
        payload = {
            "version": HISTORY_VERSION,
            "messages": [asdict(message) for message in self._messages],
        }
        try:
            with temporary_path.open(
                "w",
                encoding="utf-8",
                newline="\n",
            ) as history_file:
                json.dump(payload, history_file, ensure_ascii=False, indent=2)
                history_file.write("\n")
                history_file.flush()
                os.fsync(history_file.fileno())
            os.replace(temporary_path, self.path)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    def _preserve_damaged_file_before_overwrite(self) -> None:
        if not self._damaged_file_needs_backup or not self.path.exists():
            return
        timestamp = self._clock().strftime("%Y%m%dT%H%M%S")
        backup_path = self.path.with_name(
            f"{self.path.stem}.corrupt-{timestamp}{self.path.suffix}"
        )
        counter = 1
        while backup_path.exists():
            backup_path = self.path.with_name(
                f"{self.path.stem}.corrupt-{timestamp}-{counter}{self.path.suffix}"
            )
            counter += 1
        shutil.copy2(self.path, backup_path)
        self._damaged_file_needs_backup = False
