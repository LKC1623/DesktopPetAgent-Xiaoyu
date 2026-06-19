from PySide6.QtCore import QTimer

import main
from ai.memory_manager import MemoryManager
from app.ui_preferences import UiPreferencesManager


def test_main_starts_controller_and_exits_cleanly(qapp, monkeypatch, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controllers = []
    visibility = []
    real_controller = main.AppController

    def create_controller(application, memory_manager):
        controller = real_controller(
            application,
            memory_manager,
            image_path=tmp_path / "missing.png",
            ui_preferences_manager=ui_manager,
        )
        controllers.append(controller)
        return controller

    def observe_visibility_and_quit():
        controller = controllers[0]
        visibility.append(
            (
                controller.desktop_pet_window.isVisible(),
                controller.main_window.isVisible(),
            )
        )
        qapp.quit()

    monkeypatch.setattr(main, "MemoryManager", lambda: manager)
    monkeypatch.setattr(main, "AppController", create_controller)
    QTimer.singleShot(0, observe_visibility_and_quit)

    exit_code = main.main()

    assert exit_code == 0
    assert len(controllers) == 1
    assert visibility == [(True, False)]
