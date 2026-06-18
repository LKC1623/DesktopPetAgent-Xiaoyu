from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from ai.memory_manager import MemoryManager


class SettingsWindow(QDialog):
    """Edit the profile and notify listeners after a successful save."""

    profile_saved = Signal(dict)

    def __init__(
        self,
        memory_manager: MemoryManager,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._memory_manager = memory_manager
        self.setWindowTitle("设置")
        self.setMinimumWidth(480)

        self.user_name_edit = QLineEdit(str(profile["user_name"]))
        self.pet_name_edit = QLineEdit(str(profile["pet_name"]))
        self.project_name_edit = QLineEdit(str(profile["project_name"]))
        self.personality_edit = QPlainTextEdit(str(profile["personality"]))
        self.relationship_edit = QLineEdit(str(profile["relationship"]))
        self.goals_edit = QPlainTextEdit("\n".join(profile["goals"]))

        form = QFormLayout()
        form.addRow("用户称呼", self.user_name_edit)
        form.addRow("桌宠名字", self.pet_name_edit)
        form.addRow("项目名称", self.project_name_edit)
        form.addRow("性格描述", self.personality_edit)
        form.addRow("关系定位", self.relationship_edit)
        form.addRow("目标列表（每行一个）", self.goals_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save_settings)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def save_settings(self) -> None:
        updates = {
            "user_name": self.user_name_edit.text(),
            "pet_name": self.pet_name_edit.text(),
            "project_name": self.project_name_edit.text(),
            "personality": self.personality_edit.toPlainText(),
            "relationship": self.relationship_edit.text(),
            "goals": [
                line.strip()
                for line in self.goals_edit.toPlainText().splitlines()
                if line.strip()
            ],
        }

        try:
            profile = self._memory_manager.save_profile(updates)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "保存失败", f"无法保存配置：{error}")
            return

        self.profile_saved.emit(profile)
        self.accept()
