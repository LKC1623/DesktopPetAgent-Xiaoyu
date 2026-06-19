from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest

from ai.memory_manager import DEFAULT_PROFILE
from app.pet_widgets import PetActionBubble, PetNameBadge


def test_name_badge_displays_and_refreshes_pet_name(qapp):
    badge = PetNameBadge(DEFAULT_PROFILE)

    assert badge.name_label.text() == "未命名"
    assert badge.toolTip() == "桌宠名：未命名"

    badge.update_profile({**DEFAULT_PROFILE, "pet_name": "小雨"})

    assert badge.name_label.text() == "小雨"
    assert badge.toolTip() == "桌宠名：小雨"


def test_action_bubble_refreshes_text_and_emits_buttons(qapp):
    bubble = PetActionBubble(DEFAULT_PROFILE)
    emitted = []
    bubble.chat_requested.connect(lambda: emitted.append("chat"))
    bubble.settings_requested.connect(lambda: emitted.append("settings"))
    bubble.show_main_requested.connect(lambda: emitted.append("show"))

    bubble.update_profile(
        {
            **DEFAULT_PROFILE,
            "pet_name": "小雨",
            "relationship": "桌面伙伴",
        }
    )
    bubble.chat_button.click()
    bubble.settings_button.click()
    bubble.show_main_button.click()

    assert bubble.greeting_label.text() == "你好，我是“小雨”"
    assert bubble.relationship_label.text() == "桌面伙伴"
    assert emitted == ["chat", "settings", "show"]


def test_action_bubble_prefers_right_and_falls_back_left(qapp):
    bubble = PetActionBubble(DEFAULT_PROFILE)
    available = QRect(0, 0, 1000, 800)
    left_anchor = QRect(100, 200, 140, 180)

    bubble.show_near(left_anchor, available)
    qapp.processEvents()

    assert bubble.x() == left_anchor.right() + bubble.EDGE_GAP
    assert available.contains(bubble.geometry())

    right_anchor = QRect(900, 200, 90, 180)
    bubble.show_near(right_anchor, available)
    qapp.processEvents()

    assert bubble.geometry().right() < right_anchor.left()
    assert available.contains(bubble.geometry())
    bubble.hide()


def test_escape_closes_action_bubble(qapp):
    bubble = PetActionBubble(DEFAULT_PROFILE)
    bubble.show_near(QRect(100, 100, 100, 180), QRect(0, 0, 1000, 800))
    qapp.processEvents()
    assert bubble.isVisible()

    QTest.keyClick(bubble, Qt.Key.Key_Escape)
    qapp.processEvents()

    assert not bubble.isVisible()


def test_pet_widgets_use_shared_theme_roles_and_soft_shadow(qapp):
    badge = PetNameBadge(DEFAULT_PROFILE)
    bubble = PetActionBubble(DEFAULT_PROFILE)

    assert badge.styleSheet() == ""
    assert bubble.styleSheet() == ""
    assert badge.graphicsEffect() is not None
    assert bubble.graphicsEffect() is not None
    assert bubble.chat_button.property("role") == "primary"
