from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
)

from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow
from app.theme import ThemedBackgroundWidget, add_soft_shadow
from app.ui_preferences import DEFAULT_UI_PREFERENCES, UiPreferencesManager


class MainWindow(QMainWindow):
    """Display the active pet profile and expose control-panel actions."""

    profile_updated = Signal(dict)
    ui_preferences_updated = Signal(dict)
    open_chat_requested = Signal()

    def __init__(
        self,
        memory_manager: MemoryManager,
        initial_profile: Mapping[str, Any] | None = None,
        ui_preferences_manager: UiPreferencesManager | None = None,
        initial_ui_preferences: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("mainWindow")
        self._memory_manager = memory_manager
        self._ui_preferences_manager = ui_preferences_manager
        self._profile = (
            dict(initial_profile)
            if initial_profile is not None
            else self._memory_manager.load_profile()
        )
        self._ui_preferences = {
            **DEFAULT_UI_PREFERENCES,
            **dict(initial_ui_preferences or {}),
        }

        self.background_widget = ThemedBackgroundWidget(self._ui_preferences)
        background_layout = QVBoxLayout(self.background_widget)
        background_layout.setContentsMargins(32, 28, 32, 28)

        self.profile_card = QFrame()
        self.profile_card.setObjectName("mainProfileCard")
        self.profile_card.setProperty("card", True)
        self.profile_card.setMaximumWidth(480)
        add_soft_shadow(self.profile_card)

        self.greeting_label = QLabel()
        self.greeting_label.hide()
        self.pet_name_label = QLabel()
        self.pet_name_label.setObjectName("mainPetName")
        self.relationship_label = QLabel()
        self.relationship_label.setProperty("muted", True)
        self.relationship_label.setWordWrap(True)

        status_dot = QLabel()
        status_dot.setObjectName("statusDot")
        status_dot.setFixedSize(8, 8)
        self.status_label = QLabel("在线")
        self.status_label.setObjectName("mainStatus")

        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(7)
        status_layout.addWidget(status_dot)
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()

        self.chat_button = QPushButton("聊天")
        self.chat_button.setProperty("role", "primary")
        self.chat_button.clicked.connect(self.open_chat_requested.emit)
        self.settings_button = QPushButton("设置")
        self.settings_button.clicked.connect(self.open_settings)

        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(10)
        actions_layout.addWidget(self.chat_button)
        actions_layout.addWidget(self.settings_button)

        card_layout = QVBoxLayout(self.profile_card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(10)
        card_layout.addLayout(status_layout)
        card_layout.addSpacing(4)
        card_layout.addWidget(self.pet_name_label)
        card_layout.addWidget(self.relationship_label)
        card_layout.addSpacing(10)
        card_layout.addLayout(actions_layout)

        background_layout.addStretch()
        background_layout.addWidget(
            self.profile_card,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        background_layout.addStretch()

        self.setCentralWidget(self.background_widget)
        self.resize(560, 380)
        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = str(self._profile["pet_name"])
        relationship = str(self._profile["relationship"])
        self.setWindowTitle(f"DesktopPetAgent - {pet_name}")
        self.greeting_label.setText(f"你好，我是“{pet_name}”")
        self.pet_name_label.setText(pet_name)
        self.relationship_label.setText(relationship)

    def refresh_ui_preferences(self, preferences: Mapping[str, Any]) -> None:
        self._ui_preferences = dict(preferences)
        self.background_widget.update_preferences(self._ui_preferences)

    def _on_profile_saved(self, profile: Mapping[str, Any]) -> None:
        self.refresh_profile(profile)
        self.profile_updated.emit(dict(profile))

    def _on_ui_preferences_saved(self, preferences: Mapping[str, Any]) -> None:
        self.refresh_ui_preferences(preferences)
        self.ui_preferences_updated.emit(dict(preferences))

    def open_settings(self) -> None:
        dialog = SettingsWindow(
            self._memory_manager,
            self._profile,
            self._ui_preferences_manager,
            self._ui_preferences,
            parent=self,
        )
        dialog.profile_saved.connect(self._on_profile_saved)
        dialog.ui_preferences_saved.connect(self._on_ui_preferences_saved)
        dialog.exec()
