from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication

from ai.memory_manager import MemoryManager
from app.chat_window import ChatWindow
from app.desktop_pet import DesktopPetWindow
from app.main_window import MainWindow
from app.theme import apply_app_theme
from app.ui_preferences import UiPreferencesManager
from config import IDLE_IMAGE_PATH, PET_MANIFEST_PATH


class AppController:
    """Coordinate the control panel and desktop pet windows."""

    def __init__(
        self,
        application: QApplication,
        memory_manager: MemoryManager,
        image_path: str | Path = IDLE_IMAGE_PATH,
        manifest_path: str | Path = PET_MANIFEST_PATH,
        ui_preferences_manager: UiPreferencesManager | None = None,
    ) -> None:
        self.application = application
        self.memory_manager = memory_manager
        self.ui_preferences_manager = (
            ui_preferences_manager or UiPreferencesManager()
        )
        profile = self.memory_manager.load_profile()
        ui_preferences = self.ui_preferences_manager.load_preferences()
        apply_app_theme(self.application, ui_preferences)

        self.main_window = MainWindow(
            self.memory_manager,
            initial_profile=profile,
            ui_preferences_manager=self.ui_preferences_manager,
            initial_ui_preferences=ui_preferences,
        )
        self.chat_window = ChatWindow(profile, ui_preferences)
        self.desktop_pet_window = DesktopPetWindow(
            profile,
            image_path,
            manifest_path,
        )

        self.main_window.profile_updated.connect(
            self.desktop_pet_window.refresh_profile
        )
        self.main_window.profile_updated.connect(self.chat_window.refresh_profile)
        self.main_window.open_chat_requested.connect(
            self.chat_window.show_and_activate
        )
        self.main_window.ui_preferences_updated.connect(
            self.apply_ui_preferences
        )
        self.desktop_pet_window.open_chat_requested.connect(
            self.chat_window.show_and_activate
        )
        self.desktop_pet_window.open_settings_requested.connect(
            self.main_window.open_settings
        )
        self.desktop_pet_window.show_main_window_requested.connect(
            self.show_main_window
        )
        self.desktop_pet_window.hide_main_window_requested.connect(
            self.main_window.hide
        )
        self.desktop_pet_window.quit_requested.connect(self.application.quit)

    def start(self) -> None:
        self.main_window.hide()
        self.desktop_pet_window.show()

    def show_main_window(self) -> None:
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def apply_ui_preferences(self, preferences: dict) -> None:
        apply_app_theme(self.application, preferences)
        self.main_window.refresh_ui_preferences(preferences)
        self.chat_window.refresh_ui_preferences(preferences)
