from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from config import PROFILE_PATH

DEFAULT_PROFILE: dict[str, Any] = {
    "user_name": "张先生",
    "pet_name": "未命名",
    "project_name": "DesktopPetAgent",
    "personality": "温柔、聪明、略带俏皮，但不过度打扰",
    "relationship": "桌面智能陪伴体",
    "goals": ["陪伴学习", "协助开发", "提醒复习", "后续支持看屏幕"],
}


class MemoryManager:
    """Create, normalize, load, and save the user profile."""

    def __init__(self, profile_path: str | Path = PROFILE_PATH) -> None:
        self.profile_path = Path(profile_path)

    def load_profile(self) -> dict[str, Any]:
        if not self.profile_path.exists():
            profile = deepcopy(DEFAULT_PROFILE)
            self._write_profile(profile)
            return profile

        with self.profile_path.open("r", encoding="utf-8") as profile_file:
            loaded = json.load(profile_file)

        if not isinstance(loaded, dict):
            raise ValueError("profile.json 的根节点必须是 JSON 对象")

        normalized = self._normalize_profile(loaded)
        if normalized != loaded:
            self._write_profile(normalized)
        return normalized

    def save_profile(self, updates: Mapping[str, Any]) -> dict[str, Any]:
        current = (
            self.load_profile()
            if self.profile_path.exists()
            else deepcopy(DEFAULT_PROFILE)
        )
        merged = {**current, **dict(updates)}
        normalized = self._normalize_profile(merged)
        self._write_profile(normalized)
        return normalized

    @staticmethod
    def _normalize_profile(profile: Mapping[str, Any]) -> dict[str, Any]:
        normalized = deepcopy(dict(profile))
        for key, value in DEFAULT_PROFILE.items():
            normalized.setdefault(key, deepcopy(value))

        for key in ("user_name", "pet_name"):
            value = normalized.get(key)
            normalized[key] = (
                value.strip()
                if isinstance(value, str) and value.strip()
                else DEFAULT_PROFILE[key]
            )

        for key in ("project_name", "personality", "relationship"):
            if not isinstance(normalized.get(key), str):
                normalized[key] = DEFAULT_PROFILE[key]

        goals = normalized.get("goals")
        if isinstance(goals, list):
            normalized["goals"] = [
                item.strip()
                for item in goals
                if isinstance(item, str) and item.strip()
            ]
        else:
            normalized["goals"] = deepcopy(DEFAULT_PROFILE["goals"])

        return normalized

    def _write_profile(self, profile: Mapping[str, Any]) -> None:
        self.profile_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.profile_path.with_suffix(
            self.profile_path.suffix + ".tmp"
        )
        with temporary_path.open("w", encoding="utf-8", newline="\n") as profile_file:
            json.dump(dict(profile), profile_file, ensure_ascii=False, indent=2)
            profile_file.write("\n")
        os.replace(temporary_path, self.profile_path)
