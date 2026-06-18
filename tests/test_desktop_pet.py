from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent

from ai.memory_manager import DEFAULT_PROFILE
from app.desktop_pet import DesktopPetWindow


def save_test_image(path: Path, width: int, height: int) -> None:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.red)
    assert image.save(str(path))


@pytest.mark.parametrize("filename", ["missing.png", "damaged.png"])
def test_missing_or_damaged_image_uses_placeholder(qapp, tmp_path, filename):
    image_path = tmp_path / filename
    if filename == "damaged.png":
        image_path.write_text("not an image", encoding="utf-8")

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)

    assert window.size().width() == 180
    assert window.size().height() == 180
    assert window.image_label.text() == "未设置形象"
    assert window.image_label.pixmap().isNull()


def test_large_image_scales_to_bounds_without_distortion(qapp, tmp_path):
    image_path = tmp_path / "large.png"
    save_test_image(image_path, 520, 800)

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (260, 400)
    assert window.size() == pixmap.size()


def test_small_image_keeps_original_size(qapp, tmp_path):
    image_path = tmp_path / "small.png"
    save_test_image(image_path, 120, 200)

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (120, 200)
    assert window.size() == pixmap.size()


def test_window_is_frameless_translucent_always_on_top_tool(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    flags = window.windowFlags()

    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.Tool
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


def test_context_menu_actions_emit_requests(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    emitted = []
    window.open_settings_requested.connect(lambda: emitted.append("settings"))
    window.show_main_window_requested.connect(lambda: emitted.append("show"))
    window.hide_main_window_requested.connect(lambda: emitted.append("hide"))
    window.quit_requested.connect(lambda: emitted.append("quit"))

    menu = window.create_context_menu()
    actions = {action.text(): action for action in menu.actions() if action.text()}
    for text in ("打开设置", "显示主窗口", "隐藏主窗口", "退出程序"):
        actions[text].trigger()

    assert emitted == ["settings", "show", "hide", "quit"]


def test_profile_refresh_updates_tooltip_and_menu_title(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")

    window.refresh_profile({**DEFAULT_PROFILE, "pet_name": "小雨"})
    menu = window.create_context_menu()

    assert window.toolTip() == "桌宠名：小雨"
    assert window.image_label.toolTip() == "桌宠名：小雨"
    assert menu.actions()[0].text() == "桌宠：小雨"
    assert not menu.actions()[0].isEnabled()


def test_left_mouse_events_move_window(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.move(100, 100)
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(10, 10),
        QPointF(110, 110),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    move = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(20, 20),
        QPointF(150, 160),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    release = QMouseEvent(
        QEvent.Type.MouseButtonRelease,
        QPointF(20, 20),
        QPointF(150, 160),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )

    window.mousePressEvent(press)
    window.mouseMoveEvent(move)
    window.mouseReleaseEvent(release)

    assert window.pos() == QPoint(140, 150)
