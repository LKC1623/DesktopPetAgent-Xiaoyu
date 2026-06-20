from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from PySide6.QtGui import QImage

from config import UI_PREFERENCES_PATH


DEFAULT_UI_PREFERENCES: dict[str, Any] = {
    "background_type": "color",
    "background_color": "#0F172A",
    "background_image": "",
    "reply_bubble_color": "teal",
}

REPLY_BUBBLE_COLOR_NAMES = frozenset(
    {"teal", "blue", "purple", "pink", "orange", "dark"}
)

_HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class UiPreferencesManager:
    """Create, validate, load, and save local UI preferences."""

    def __init__(
        self,
        preferences_path: str | Path = UI_PREFERENCES_PATH,
    ) -> None:
        self.preferences_path = Path(preferences_path)

    def load_preferences(self) -> dict[str, Any]:
        if not self.preferences_path.exists():
            preferences = deepcopy(DEFAULT_UI_PREFERENCES)
            self._write_preferences(preferences)
            return preferences

        with self.preferences_path.open("r", encoding="utf-8") as preferences_file:
            loaded = json.load(preferences_file)

        if not isinstance(loaded, dict):
            raise ValueError("ui_preferences.json 的根节点必须是 JSON 对象")

        normalized = self._normalize_preferences(loaded)
        if normalized != loaded:
            self._write_preferences(normalized)
        return normalized

    def save_preferences(self, updates: Mapping[str, Any]) -> dict[str, Any]:
        current = (
            self.load_preferences()
            if self.preferences_path.exists()
            else deepcopy(DEFAULT_UI_PREFERENCES)
        )
        normalized = self._normalize_preferences({**current, **dict(updates)})
        self._write_preferences(normalized)
        return normalized

    @staticmethod
    def _normalize_preferences(preferences: Mapping[str, Any]) -> dict[str, Any]:
        normalized = deepcopy(dict(preferences))
        for key, value in DEFAULT_UI_PREFERENCES.items():
            normalized.setdefault(key, deepcopy(value))

        background_type = normalized.get("background_type")
        if background_type not in {"color", "image"}:
            normalized["background_type"] = "color"

        background_color = normalized.get("background_color")
        if not (
            isinstance(background_color, str)
            and _HEX_COLOR_PATTERN.fullmatch(background_color)
        ):
            normalized["background_color"] = DEFAULT_UI_PREFERENCES[
                "background_color"
            ]

        background_image = normalized.get("background_image")
        if isinstance(background_image, str):
            normalized["background_image"] = background_image.strip()
        else:
            normalized["background_image"] = ""

        reply_bubble_color = normalized.get("reply_bubble_color")
        if reply_bubble_color not in REPLY_BUBBLE_COLOR_NAMES:
            normalized["reply_bubble_color"] = DEFAULT_UI_PREFERENCES[
                "reply_bubble_color"
            ]

        if normalized["background_type"] == "image":
            image_path = normalized["background_image"]
            if not image_path or QImage(image_path).isNull():
                normalized["background_type"] = "color"

        return normalized

    def _write_preferences(self, preferences: Mapping[str, Any]) -> None:
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.preferences_path.with_suffix(
            self.preferences_path.suffix + ".tmp"
        )
        with temporary_path.open(
            "w",
            encoding="utf-8",
            newline="\n",
        ) as preferences_file:
            json.dump(
                dict(preferences),
                preferences_file,
                ensure_ascii=False,
                indent=2,
            )
            preferences_file.write("\n")
        os.replace(temporary_path, self.preferences_path)
