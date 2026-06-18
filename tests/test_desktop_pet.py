import json
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent

from ai.memory_manager import DEFAULT_PROFILE
from app.desktop_pet import DesktopPetWindow


def save_test_image(path: Path, width: int, height: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.red)
    assert image.save(str(path))


def create_test_manifest(root: Path) -> Path:
    animations = {}
    for animation_name in ("idle", "blink", "wave"):
        frame_name = f"{animation_name}/00.png"
        save_test_image(root / frame_name, 256, 320)
        animations[animation_name] = {
            "frames": [frame_name],
            "durations_ms": [100],
            "loop": animation_name == "idle",
        }
        if animation_name != "idle":
            animations[animation_name]["return_to"] = "idle"
    manifest_path = root / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "version": 1,
                "canvas": [256, 320],
                "default_animation": "idle",
                "animations": animations,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest_path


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

    assert (pixmap.width(), pixmap.height()) == (117, 180)
    assert window.size() == pixmap.size()


def test_small_image_keeps_original_size(qapp, tmp_path):
    image_path = tmp_path / "small.png"
    save_test_image(image_path, 90, 120)

    window = DesktopPetWindow(DEFAULT_PROFILE, image_path)
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (90, 120)
    assert window.size() == pixmap.size()


def test_valid_manifest_uses_animation_frames(qapp, tmp_path):
    manifest_path = create_test_manifest(tmp_path / "pet")
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing-static.png",
        manifest_path,
        blink_interval_provider=lambda: 999_999,
    )

    assert window.animation_player.is_available
    assert window.animation_player.current_animation == "idle"
    assert (window.image_label.pixmap().width(), window.image_label.pixmap().height()) == (
        144,
        180,
    )
    window.animation_player.stop()


def test_missing_manifest_falls_back_to_static_image(qapp, tmp_path):
    static_path = tmp_path / "static.png"
    save_test_image(static_path, 100, 150)

    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        static_path,
        tmp_path / "missing-manifest.json",
    )

    assert not window.animation_player.is_available
    assert (window.image_label.pixmap().width(), window.image_label.pixmap().height()) == (
        100,
        150,
    )


def test_invalid_animation_frame_falls_back_to_static_image(qapp, tmp_path):
    manifest_path = create_test_manifest(tmp_path / "pet")
    (manifest_path.parent / "wave" / "00.png").write_text(
        "damaged",
        encoding="utf-8",
    )
    static_path = tmp_path / "static.png"
    save_test_image(static_path, 100, 150)

    window = DesktopPetWindow(DEFAULT_PROFILE, static_path, manifest_path)

    assert not window.animation_player.is_available
    assert not window.image_label.pixmap().isNull()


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
