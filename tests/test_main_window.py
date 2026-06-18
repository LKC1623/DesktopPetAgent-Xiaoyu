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
