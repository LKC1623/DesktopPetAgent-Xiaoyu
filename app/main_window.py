from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow


class MainWindow(QMainWindow):
    """Display the active pet profile and open the settings dialog."""

    profile_updated = Signal(dict)

    def __init__(
        self,
        memory_manager: MemoryManager,
        initial_profile: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__()
        self._memory_manager = memory_manager
        self._profile = (
            dict(initial_profile)
            if initial_profile is not None
            else self._memory_manager.load_profile()
        )

        self.greeting_label = QLabel()
        self.greeting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.settings_button = QPushButton("设置")
        self.settings_button.clicked.connect(self.open_settings)

        layout = QVBoxLayout()
        layout.addStretch()
        layout.addWidget(self.greeting_label)
        layout.addWidget(
            self.settings_button,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        layout.addStretch()

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)
        self.resize(520, 320)
        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = str(self._profile["pet_name"])
        self.setWindowTitle(f"DesktopPetAgent - {pet_name}")
        self.greeting_label.setText(f"你好，我是“{pet_name}”")

    def _on_profile_saved(self, profile: Mapping[str, Any]) -> None:
        self.refresh_profile(profile)
        self.profile_updated.emit(dict(profile))

    def open_settings(self) -> None:
        dialog = SettingsWindow(self._memory_manager, self._profile, self)
        dialog.profile_saved.connect(self._on_profile_saved)
        dialog.exec()
