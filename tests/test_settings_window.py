from PySide6.QtWidgets import QFrame

from ai.memory_manager import MemoryManager
from app.settings_window import SettingsWindow
from app.ui_preferences import DEFAULT_UI_PREFERENCES, UiPreferencesManager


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


def test_settings_window_contains_profile_and_appearance_groups(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    profile = manager.load_profile()
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    dialog = SettingsWindow(
        manager,
        profile,
        ui_manager,
        DEFAULT_UI_PREFERENCES,
    )

    assert dialog.findChild(QFrame, "basicInfoCard") is not None
    assert dialog.findChild(QFrame, "personaCard") is not None
    assert dialog.findChild(QFrame, "goalsCard") is not None
    assert dialog.findChild(QFrame, "appearanceCard") is not None
    assert [
        dialog.reply_bubble_color_combo.itemData(index)
        for index in range(dialog.reply_bubble_color_combo.count())
    ] == ["teal", "blue", "purple", "pink", "orange", "dark"]
    assert dialog.save_button.property("role") == "primary"


def test_settings_save_persists_and_emits_ui_preferences(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    profile = manager.load_profile()
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    dialog = SettingsWindow(
        manager,
        profile,
        ui_manager,
        DEFAULT_UI_PREFERENCES,
    )
    emitted = []
    dialog.ui_preferences_saved.connect(emitted.append)
    dialog.background_type_combo.setCurrentIndex(0)
    dialog.background_color_edit.setText("#112233")
    dialog.reply_bubble_color_combo.setCurrentIndex(
        dialog.reply_bubble_color_combo.findData("purple")
    )

    dialog.save_settings()

    assert emitted[0]["background_type"] == "color"
    assert emitted[0]["background_color"] == "#112233"
    assert emitted[0]["reply_bubble_color"] == "purple"
    assert ui_manager.load_preferences() == emitted[0]


def test_reset_appearance_restores_teal_reply_bubble(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    dialog = SettingsWindow(
        manager,
        manager.load_profile(),
        ui_manager,
        {**DEFAULT_UI_PREFERENCES, "reply_bubble_color": "orange"},
    )

    dialog._reset_appearance()

    assert dialog.reply_bubble_color_combo.currentData() == "teal"


def test_settings_cancel_does_not_create_ui_preferences(qapp, tmp_path):
    manager = MemoryManager(tmp_path / "profile.json")
    profile = manager.load_profile()
    ui_manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    dialog = SettingsWindow(
        manager,
        profile,
        ui_manager,
        DEFAULT_UI_PREFERENCES,
    )

    dialog.reject()

    assert not ui_manager.preferences_path.exists()
