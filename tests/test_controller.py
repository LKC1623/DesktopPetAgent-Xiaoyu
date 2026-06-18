from ai.memory_manager import MemoryManager
from app.controller import AppController


def test_controller_start_shows_pet_and_hides_main(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
    )

    controller.start()
    qapp.processEvents()

    assert controller.desktop_pet_window.isVisible()
    assert not controller.main_window.isVisible()
    controller.desktop_pet_window.hide()


def test_profile_update_synchronizes_main_and_pet(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
    )
    saved = manager.save_profile({"pet_name": "小雨"})

    controller.main_window._on_profile_saved(saved)

    assert controller.main_window.windowTitle() == "DesktopPetAgent - 小雨"
    assert controller.desktop_pet_window.toolTip() == "桌宠名：小雨"
