from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from app.theme import (
    PRIMARY,
    ThemedBackgroundWidget,
    apply_app_theme,
    build_stylesheet,
)
from app.ui_preferences import DEFAULT_UI_PREFERENCES


def test_stylesheet_contains_shared_interaction_states():
    stylesheet = build_stylesheet(DEFAULT_UI_PREFERENCES)

    assert PRIMARY in stylesheet
    assert "QPushButton:hover" in stylesheet
    assert "QPushButton:pressed" in stylesheet
    assert "QLineEdit:focus" in stylesheet
    assert "QPlainTextEdit:focus" in stylesheet
    assert "#desktopPetWindow" in stylesheet


def test_stylesheet_contains_scoped_quick_chat_surface():
    stylesheet = build_stylesheet(DEFAULT_UI_PREFERENCES)

    assert "QWidget#quickChatWindow" in stylesheet
    assert "QFrame#quickChatCard" in stylesheet
    assert "QLabel#quickChatTitle" in stylesheet
    assert "QLabel#quickChatStatus" in stylesheet
    assert "QLineEdit#quickChatInput" in stylesheet
    assert "QPushButton#quickChatSendButton" in stylesheet


def test_apply_app_theme_sets_font_and_stylesheet(qapp):
    apply_app_theme(qapp, DEFAULT_UI_PREFERENCES)

    assert qapp.styleSheet() == build_stylesheet(DEFAULT_UI_PREFERENCES)
    assert qapp.font().pointSize() >= 10


def test_background_widget_renders_selected_color(qapp):
    widget = ThemedBackgroundWidget(
        {**DEFAULT_UI_PREFERENCES, "background_color": "#112233"}
    )
    widget.resize(40, 30)
    rendered = QImage(widget.size(), QImage.Format.Format_ARGB32)
    rendered.fill(Qt.GlobalColor.transparent)

    widget.render(rendered)

    assert rendered.pixelColor(20, 15) == QColor("#112233")


def test_background_widget_scales_valid_image_without_changing_mode(qapp, tmp_path):
    image_path = tmp_path / "background.png"
    image = QImage(20, 10, QImage.Format.Format_ARGB32)
    image.fill(QColor("#445566"))
    assert image.save(str(image_path))
    preferences = {
        **DEFAULT_UI_PREFERENCES,
        "background_type": "image",
        "background_image": str(image_path),
    }
    widget = ThemedBackgroundWidget(preferences)
    widget.resize(40, 40)
    rendered = QImage(widget.size(), QImage.Format.Format_ARGB32)
    rendered.fill(Qt.GlobalColor.transparent)

    widget.render(rendered)

    assert widget.preferences["background_type"] == "image"
    assert rendered.pixelColor(20, 20) == QColor("#445566")
