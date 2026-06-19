from ai.memory_manager import MemoryManager
from app.main_window import MainWindow


def test_main_window_loads_profile_and_refreshes(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)

    assert window.windowTitle() == "DesktopPetAgent - 未命名"
    assert window.greeting_label.text() == "你好，我是“未命名”"

    saved = manager.save_profile({"pet_name": "小航"})
    window.refresh_profile(saved)

    assert window.windowTitle() == "DesktopPetAgent - 小航"
    assert window.greeting_label.text() == "你好，我是“小航”"


def test_saved_profile_refreshes_window_and_emits_signal(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)
    emitted = []
    window.profile_updated.connect(emitted.append)
    saved = manager.save_profile({"pet_name": "小雨"})

    window._on_profile_saved(saved)

    assert window.windowTitle() == "DesktopPetAgent - 小雨"
    assert window.greeting_label.text() == "你好，我是“小雨”"
    assert emitted == [saved]


def test_main_window_accepts_initial_profile_without_reading_disk(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    initial_profile = manager.save_profile({"pet_name": "小雨"})
    manager.profile_path.unlink()

    window = MainWindow(manager, initial_profile=initial_profile)

    assert window.windowTitle() == "DesktopPetAgent - 小雨"
    assert not manager.profile_path.exists()


def test_main_window_displays_profile_card_and_emits_chat_request(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)
    emitted = []
    window.open_chat_requested.connect(lambda: emitted.append("chat"))

    window.chat_button.click()

    assert window.relationship_label.text() == "桌面智能陪伴体"
    assert window.status_label.text() == "在线"
    assert window.background_widget.objectName() == "themedBackground"
    assert emitted == ["chat"]


def test_main_window_refreshes_relationship_text(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    window = MainWindow(manager)

    window.refresh_profile(
        {
            **manager.load_profile(),
            "pet_name": "小雨",
            "relationship": "一起学习的桌面伙伴",
        }
    )

    assert window.pet_name_label.text() == "小雨"
    assert window.relationship_label.text() == "一起学习的桌面伙伴"
