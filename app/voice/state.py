from __future__ import annotations

from enum import Enum


class LiveVoiceState(str, Enum):
    DISABLED = "disabled"
    IDLE = "idle"
    STARTING = "starting"
    LISTENING = "listening"
    SPEAKING = "speaking"
    STOPPING = "stopping"
    ERROR = "error"
    CLOSED = "closed"
