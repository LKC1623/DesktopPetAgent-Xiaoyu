from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class AgentNote:
    note_id: str
    title: str
    content: str
    created_at: datetime
    updated_at: datetime

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "note_id": self.note_id,
            "title": self.title,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class AgentNoteSummary:
    note_id: str
    title: str
    created_at: datetime
    safe_summary: str

    def to_safe_dict(self) -> dict[str, str]:
        return {
            "note_id": self.note_id,
            "title": self.title,
            "created_at": self.created_at.isoformat(),
            "safe_summary": self.safe_summary,
        }
