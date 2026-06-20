import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from app.ui_preferences import DEFAULT_UI_PREFERENCES, UiPreferencesManager


def test_missing_preferences_are_created_with_defaults(tmp_path):
    preferences_path = tmp_path / "memory" / "ui_preferences.json"
    manager = UiPreferencesManager(preferences_path)

    preferences = manager.load_preferences()

    assert preferences == DEFAULT_UI_PREFERENCES
    assert json.loads(preferences_path.read_text(encoding="utf-8")) == (
        DEFAULT_UI_PREFERENCES
    )
    assert preferences["reply_bubble_color"] == "teal"


def test_invalid_fields_fall_back_and_unknown_fields_are_preserved(tmp_path):
    preferences_path = tmp_path / "ui_preferences.json"
    preferences_path.write_text(
        json.dumps(
            {
                "background_type": "unsupported",
                "background_color": "red",
                "background_image": 123,
                "reply_bubble_color": "rainbow",
                "future_flag": True,
            }
        ),
        encoding="utf-8",
    )

    preferences = UiPreferencesManager(preferences_path).load_preferences()

    assert preferences["background_type"] == "color"
    assert preferences["background_color"] == "#0F172A"
    assert preferences["background_image"] == ""
    assert preferences["reply_bubble_color"] == "teal"
    assert preferences["future_flag"] is True


def test_valid_reply_bubble_color_is_preserved(tmp_path):
    manager = UiPreferencesManager(tmp_path / "ui_preferences.json")

    saved = manager.save_preferences({"reply_bubble_color": "purple"})

    assert saved["reply_bubble_color"] == "purple"
    assert manager.load_preferences()["reply_bubble_color"] == "purple"


def test_save_preferences_merges_and_persists_color(tmp_path):
    manager = UiPreferencesManager(tmp_path / "ui_preferences.json")
    manager.save_preferences({"future_flag": "keep"})

    saved = manager.save_preferences({"background_color": "#112233"})

    assert saved["background_color"] == "#112233"
    assert saved["future_flag"] == "keep"
    assert json.loads(manager.preferences_path.read_text(encoding="utf-8")) == saved


def test_valid_image_mode_is_kept_and_missing_image_falls_back(tmp_path):
    image_path = tmp_path / "background.png"
    image = QImage(20, 12, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.blue)
    assert image.save(str(image_path))
    manager = UiPreferencesManager(tmp_path / "ui_preferences.json")

    saved = manager.save_preferences(
        {
            "background_type": "image",
            "background_image": str(image_path),
        }
    )
    assert saved["background_type"] == "image"

    image_path.unlink()
    loaded = manager.load_preferences()

    assert loaded["background_type"] == "color"
    assert loaded["background_image"] == str(image_path)
