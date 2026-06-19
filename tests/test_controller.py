from ai.memory_manager import MemoryManager
from app.controller import AppController
from app.ui_preferences import UiPreferencesManager


def test_controller_start_shows_pet_and_hides_main(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.start()
    qapp.processEvents()

    assert controller.desktop_pet_window.isVisible()
    assert not controller.main_window.isVisible()
    assert not controller.chat_window.isVisible()
    controller.desktop_pet_window.hide()


def test_controller_opens_chat_window_from_pet_request(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.desktop_pet_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_profile_update_synchronizes_main_and_pet(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )
    saved = manager.save_profile(
        {
            "user_name": "航",
            "pet_name": "小雨",
            "relationship": "一起学习的桌面伙伴",
        }
    )

    controller.main_window._on_profile_saved(saved)

    assert controller.main_window.windowTitle() == "DesktopPetAgent - 小雨"
    assert controller.desktop_pet_window.toolTip() == "桌宠名：小雨"
    assert controller.desktop_pet_window.name_badge.name_label.text() == "小雨"
    assert controller.chat_window.windowTitle() == "和小雨聊天"
    assert controller.chat_window.generate_mock_reply("收到吗") == (
        "我收到啦，航。真正的大模型对话会在后续版本接入。"
    )
    assert (
        controller.desktop_pet_window.action_bubble.greeting_label.text()
        == "你好，我是“小雨”"
    )
    assert (
        controller.desktop_pet_window.action_bubble.relationship_label.text()
        == "一起学习的桌面伙伴"
    )


def test_controller_opens_chat_from_main_window_request(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )

    controller.main_window.open_chat_requested.emit()
    qapp.processEvents()

    assert controller.chat_window.isVisible()
    controller.chat_window.close()


def test_controller_applies_updated_preferences_to_windows(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    controller = AppController(
        qapp,
        manager,
        image_path=tmp_path / "missing.png",
        manifest_path=tmp_path / "missing-manifest.json",
        ui_preferences_manager=ui_manager,
    )
    updated = {
        "background_type": "color",
        "background_color": "#112233",
        "background_image": "",
    }

    controller.main_window.ui_preferences_updated.emit(updated)

    assert controller.main_window.background_widget.preferences == updated
    assert controller.chat_window.background_widget.preferences == updated
    assert "#112233" in qapp.styleSheet()
