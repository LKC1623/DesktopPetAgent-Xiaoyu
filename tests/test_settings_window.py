from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow


def test_settings_save_persists_lines_and_emits_profile(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    profile = manager.load_profile()
    dialog = SettingsWindow(manager, profile)
    emitted = []
    dialog.profile_saved.connect(emitted.append)
    dialog.user_name_edit.setText("  ")
    dialog.pet_name_edit.setText("小航")
    dialog.goals_edit.setPlainText("学习\n\n协助开发\n")

    dialog.save_settings()

    assert emitted[0]["user_name"] == "张先生"
    assert emitted[0]["pet_name"] == "小航"
    assert emitted[0]["goals"] == ["学习", "协助开发"]
    assert manager.load_profile() == emitted[0]
