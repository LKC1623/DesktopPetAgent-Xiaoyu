import json
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QImage, QMouseEvent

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

    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        image_path,
        tmp_path / "missing-manifest.json",
    )

    assert window.size().width() == 180
    assert window.size().height() == 180
    assert window.image_label.text() == "未设置形象"
    assert window.image_label.pixmap().isNull()


def test_large_image_scales_to_bounds_without_distortion(qapp, tmp_path):
    image_path = tmp_path / "large.png"
    save_test_image(image_path, 520, 800)

    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        image_path,
        tmp_path / "missing-manifest.json",
    )
    pixmap = window.image_label.pixmap()

    assert (pixmap.width(), pixmap.height()) == (117, 180)
    assert window.size() == pixmap.size()


def test_small_image_keeps_original_size(qapp, tmp_path):
    image_path = tmp_path / "small.png"
    save_test_image(image_path, 90, 120)

    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        image_path,
        tmp_path / "missing-manifest.json",
    )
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
    assert window.objectName() == "desktopPetWindow"
    assert window.image_label.objectName() == "petImageLabel"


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
    assert window.name_badge.name_label.text() == "小雨"
    assert window.action_bubble.greeting_label.text() == "你好，我是“小雨”"
    assert window.action_bubble.relationship_label.text() == DEFAULT_PROFILE[
        "relationship"
    ]


def test_profile_refresh_updates_bubble_relationship(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")

    window.refresh_profile(
        {
            **DEFAULT_PROFILE,
            "pet_name": "小雨",
            "relationship": "一起学习的桌面伙伴",
        }
    )

    assert window.action_bubble.greeting_label.text() == "你好，我是“小雨”"
    assert window.action_bubble.relationship_label.text() == "一起学习的桌面伙伴"


def test_hover_shows_and_leave_hides_name_badge(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    enter = QEnterEvent(QPointF(1, 1), QPointF(1, 1), QPointF(1, 1))

    window.enterEvent(enter)
    assert window.name_badge.isVisible()

    window.leaveEvent(QEvent(QEvent.Type.Leave))
    assert not window.name_badge.isVisible()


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
    assert window.action_bubble is None or not window.action_bubble.isVisible()


def test_light_tap_plays_wave_and_toggles_action_bubble(qapp, tmp_path):
    manifest_path = create_test_manifest(tmp_path / "pet")
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        manifest_path,
        blink_interval_provider=lambda: 999_999,
    )
    window.show()
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(10, 10),
        QPointF(110, 110),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    release = QMouseEvent(
        QEvent.Type.MouseButtonRelease,
        QPointF(13, 12),
        QPointF(113, 112),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )

    window.mousePressEvent(press)
    window.mouseReleaseEvent(release)

    assert window.animation_player.current_animation == "wave"
    assert window.action_bubble.isVisible()

    first_bubble = window.action_bubble
    window.mousePressEvent(press)
    window.mouseReleaseEvent(release)
    assert window.action_bubble is not None
    assert window.action_bubble is not first_bubble
    assert window.action_bubble.isVisible()
    assert not first_bubble.isVisible()
    window.animation_player.stop()


def test_light_tap_toggles_bubble_when_using_fallback(qapp, tmp_path):
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        tmp_path / "missing-manifest.json",
    )
    window.show()
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(10, 10),
        QPointF(110, 110),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    release = QMouseEvent(
        QEvent.Type.MouseButtonRelease,
        QPointF(10, 10),
        QPointF(110, 110),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )

    window.mousePressEvent(press)
    window.mouseReleaseEvent(release)

    assert not window.animation_player.is_available
    assert window.action_bubble.isVisible()


def test_action_bubble_buttons_forward_window_requests(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    emitted = []
    window.open_chat_requested.connect(lambda: emitted.append("chat"))
    window.open_settings_requested.connect(lambda: emitted.append("settings"))
    window.show_main_window_requested.connect(lambda: emitted.append("show"))

    window.show()
    window.show_action_bubble()
    assert window.action_bubble is not None
    window.action_bubble.chat_button.click()
    window.show_action_bubble()
    assert window.action_bubble is not None
    window.action_bubble.settings_button.click()
    window.show_action_bubble()
    assert window.action_bubble is not None
    window.action_bubble.show_main_button.click()

    assert emitted == ["chat", "settings", "show"]


def test_play_pet_animation_allows_only_existing_safe_names(qapp, tmp_path):
    manifest_path = create_test_manifest(tmp_path / "pet")
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        manifest_path,
        blink_interval_provider=lambda: 999_999,
    )

    assert window.play_pet_animation("wave") is True
    assert window.animation_player.current_animation == "wave"
    assert window.play_pet_animation("dance") is False
    assert window.play_pet_animation("../wave") is False
    assert window.animation_player.current_animation == "wave"
    window.animation_player.stop()


def test_play_pet_animation_returns_false_without_animation_assets(
    qapp,
    tmp_path,
):
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        tmp_path / "missing-manifest.json",
    )

    assert window.play_pet_animation("wave") is False


def test_show_pet_bubble_hides_action_bubble_and_truncates(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    window.show_action_bubble()
    qapp.processEvents()
    assert window.action_bubble is not None
    assert window.action_bubble.isVisible()

    window.show_pet_bubble("雨" * 81)
    qapp.processEvents()

    assert window.action_bubble is None
    assert window.reply_bubble.isVisible()
    assert window.reply_bubble.message_label.text() == ("雨" * 80) + "…"
    window.reply_bubble.hide()
    window.hide()


def test_show_pet_bubble_replaces_previous_message(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()

    window.show_pet_bubble("第一条回复")
    qapp.processEvents()
    first_bubble = window.reply_bubble
    assert first_bubble is not None
    assert window.reply_bubble.message_label.text() == "第一条回复"

    window.show_pet_bubble("第二条回复")
    qapp.processEvents()
    second_bubble = window.reply_bubble

    assert second_bubble is not None
    assert second_bubble is not first_bubble
    assert second_bubble.message_label.text() == "第二条回复"
    assert "第一条回复" not in second_bubble.message_label.text()
    window._destroy_reply_bubble()
    window.hide()


def test_new_reply_bubble_uses_latest_ui_preference_theme(qapp, tmp_path):
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        ui_preferences={"reply_bubble_color": "blue"},
    )
    window.show()

    window.show_pet_bubble("蓝色回复")
    qapp.processEvents()
    first_bubble = window.reply_bubble
    assert first_bubble is not None
    assert first_bubble.theme_name == "blue"

    window.refresh_ui_preferences({"reply_bubble_color": "purple"})
    window.show_pet_bubble("紫色回复")
    qapp.processEvents()

    assert window.reply_bubble is not None
    assert window.reply_bubble is not first_bubble
    assert window.reply_bubble.theme_name == "purple"
    window._destroy_reply_bubble()
    window.hide()


def test_invalid_reply_bubble_preference_falls_back_to_teal(qapp, tmp_path):
    window = DesktopPetWindow(
        DEFAULT_PROFILE,
        tmp_path / "missing.png",
        ui_preferences={"reply_bubble_color": "rainbow"},
    )
    window.show()

    window.show_pet_bubble("安全回退")
    qapp.processEvents()

    assert window.reply_bubble is not None
    assert window.reply_bubble.theme_name == "teal"
    window._destroy_reply_bubble()
    window.hide()


def test_show_pet_bubble_keeps_only_latest_reply_bubble(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    bubbles = []

    for text in ("第一条", "第二条", "第三条"):
        previous = window.reply_bubble
        window.show_pet_bubble(text)
        qapp.processEvents()
        assert window.reply_bubble is not None
        assert window.reply_bubble is not previous
        bubbles.append(window.reply_bubble)

    assert len({id(bubble) for bubble in bubbles}) == 3
    assert window.reply_bubble is bubbles[-1]
    assert window.reply_bubble.message_label.text() == "第三条"
    assert window.reply_bubble.isVisible()
    assert not bubbles[0].isVisible()
    assert not bubbles[1].isVisible()
    window._destroy_reply_bubble()
    window.hide()


def test_old_reply_bubble_timeout_cannot_clear_new_reply_bubble(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()

    window.show_pet_bubble("第一条")
    qapp.processEvents()
    first_bubble = window.reply_bubble
    window.show_pet_bubble("第二条")
    qapp.processEvents()
    second_bubble = window.reply_bubble

    assert first_bubble is not None
    assert second_bubble is not None
    assert second_bubble is not first_bubble

    window._clear_reply_bubble_if_current(first_bubble)
    qapp.processEvents()

    assert window.reply_bubble is second_bubble
    assert second_bubble.isVisible()
    assert second_bubble.message_label.text() == "第二条"
    window._destroy_reply_bubble()
    window.hide()


def test_light_tap_hides_reply_bubble_before_showing_action_bubble(
    qapp,
    tmp_path,
):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    window.show_pet_bubble("短回复")
    qapp.processEvents()
    assert window.reply_bubble.isVisible()

    window._handle_light_tap()
    qapp.processEvents()

    assert window.reply_bubble is None or not window.reply_bubble.isVisible()
    assert window.action_bubble is not None
    assert window.action_bubble.isVisible()
    window.action_bubble.hide()
    window.hide()


def test_show_action_bubble_restores_visibility_after_reply_bubble(
    qapp,
    tmp_path,
):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    window.show_pet_bubble("短回复")
    qapp.processEvents()
    assert window.reply_bubble.isVisible()

    window.show_action_bubble()
    qapp.processEvents()

    assert window.reply_bubble is None or not window.reply_bubble.isVisible()
    assert window.action_bubble is not None
    assert window.action_bubble.isVisible()
    assert window.action_bubble.greeting_label.isVisible()
    assert window.action_bubble.relationship_label.isVisible()
    assert window.action_bubble.chat_button.isVisible()
    assert window.action_bubble.settings_button.isVisible()
    assert window.action_bubble.show_main_button.isVisible()
    window.action_bubble.hide()
    window.hide()


def test_action_bubble_survives_repeated_show_hide_cycles(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    bubbles = []

    for _ in range(3):
        window.show_action_bubble()
        qapp.processEvents()
        assert window.action_bubble is not None
        bubbles.append(window.action_bubble)
        assert window.action_bubble.isVisible()
        assert window.action_bubble.chat_button.isVisible()
        assert window.action_bubble.settings_button.isVisible()
        assert window.action_bubble.show_main_button.isVisible()
        window._destroy_action_bubble()
        qapp.processEvents()

    assert len({id(bubble) for bubble in bubbles}) == 3
    assert window.action_bubble is None
    window.hide()


def test_show_action_bubble_rebuilds_instance_each_time(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()

    window.show_action_bubble()
    qapp.processEvents()
    first_bubble = window.action_bubble

    assert first_bubble is not None
    assert first_bubble.isVisible()
    assert first_bubble.chat_button.isVisible()
    assert first_bubble.settings_button.isVisible()
    assert first_bubble.show_main_button.isVisible()

    window._destroy_action_bubble()
    qapp.processEvents()
    assert window.action_bubble is None
    assert not first_bubble.isVisible()

    window.show_action_bubble()
    qapp.processEvents()
    second_bubble = window.action_bubble

    assert second_bubble is not None
    assert second_bubble is not first_bubble
    assert second_bubble.isVisible()
    assert second_bubble.greeting_label.isVisible()
    assert second_bubble.relationship_label.isVisible()
    assert second_bubble.chat_button.isVisible()
    assert second_bubble.settings_button.isVisible()
    assert second_bubble.show_main_button.isVisible()
    window._destroy_action_bubble()
    window.hide()


def test_show_action_bubble_rebuilds_when_called_repeatedly(qapp, tmp_path):
    window = DesktopPetWindow(DEFAULT_PROFILE, tmp_path / "missing.png")
    window.show()
    bubbles = []

    for _ in range(3):
        previous = window.action_bubble
        window.show_action_bubble()
        qapp.processEvents()
        assert window.action_bubble is not None
        assert window.action_bubble is not previous
        assert window.action_bubble.isVisible()
        assert window.action_bubble.chat_button.isVisible()
        bubbles.append(window.action_bubble)

    assert len({id(bubble) for bubble in bubbles}) == 3
    assert window.action_bubble is bubbles[-1]
    assert window.action_bubble.isVisible()
    window._destroy_action_bubble()
    window.hide()
