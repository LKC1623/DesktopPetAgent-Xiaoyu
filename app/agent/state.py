from __future__ import annotations

from enum import Enum


class AgentState(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    EXECUTING = "executing"
    COMPLETED = "completed"
    ERROR = "error"
    CANCELLED = "cancelled"


class ToolRisk(str, Enum):
    READ_ONLY = "read_only"
    LOCAL_SIDE_EFFECT = "local_side_effect"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"
    DESTRUCTIVE = "destructive"
