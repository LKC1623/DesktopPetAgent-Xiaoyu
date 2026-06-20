import pytest

from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFrame, QPushButton

from ai.memory_manager import DEFAULT_PROFILE
from app.pet_widgets import PetActionBubble, PetNameBadge, PetReplyBubble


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
    reply_bubble = PetReplyBubble()

    assert badge.styleSheet() == ""
    assert bubble.styleSheet() == ""
    assert reply_bubble.styleSheet() != ""
    assert badge.graphicsEffect() is not None
    assert bubble.graphicsEffect() is not None
    assert reply_bubble.card.graphicsEffect() is not None
    assert bubble.chat_button.property("role") == "primary"


def test_reply_bubble_defaults_to_high_contrast_teal_theme(qapp):
    bubble = PetReplyBubble()

    assert bubble.theme_name == "teal"
    assert "QFrame#replyBubbleCard" in bubble.styleSheet()
    assert "#0F766E" in bubble.styleSheet()
    assert "#5EEAD4" in bubble.styleSheet()
    assert "#F8FAFC" in bubble.styleSheet()


@pytest.mark.parametrize(
    ("theme_name", "background", "border"),
    [
        ("blue", "#1D4ED8", "#93C5FD"),
        ("purple", "#6D28D9", "#C4B5FD"),
        ("pink", "#BE185D", "#F9A8D4"),
        ("orange", "#C2410C", "#FDBA74"),
        ("dark", "#111827", "#64748B"),
    ],
)
def test_reply_bubble_applies_allowlisted_theme(
    qapp,
    theme_name,
    background,
    border,
):
    bubble = PetReplyBubble(theme_name=theme_name)

    assert bubble.theme_name == theme_name
    assert background in bubble.styleSheet()
    assert border in bubble.styleSheet()
    assert "#F8FAFC" in bubble.styleSheet()


def test_reply_bubble_invalid_theme_falls_back_to_teal(qapp):
    bubble = PetReplyBubble(theme_name="rainbow")

    assert bubble.theme_name == "teal"
    assert "#0F766E" in bubble.styleSheet()


def test_reply_bubble_uses_real_inner_card_for_text(qapp):
    bubble = PetReplyBubble()
    card = bubble.findChild(QFrame, "replyBubbleCard")

    assert card is bubble.card
    assert card.parentWidget() is bubble
    assert bubble.message_label.objectName() == "replyBubbleText"
    assert bubble.message_label.parentWidget() is card
    assert bubble.windowFlags() & Qt.WindowType.Tool
    assert bubble.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert not card.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert "background-color:" in bubble.styleSheet()
    assert "border:" in bubble.styleSheet()


def test_reply_bubble_displays_plain_text_without_buttons(qapp):
    bubble = PetReplyBubble()

    bubble.show_text(
        "我在这里。",
        QRect(100, 100, 120, 180),
        QRect(0, 0, 1000, 800),
    )
    qapp.processEvents()

    assert bubble.isVisible()
    assert bubble.message_label.text() == "我在这里。"
    assert bubble.findChildren(QPushButton) == []
    bubble.hide()


def test_reply_bubble_set_message_replaces_previous_text(qapp):
    bubble = PetReplyBubble()

    bubble.set_message("第一句")
    qapp.processEvents()
    assert bubble.message_label.text() == "第一句"

    bubble.set_message("第二句")
    qapp.processEvents()

    assert bubble.message_label.text() == "第二句"
    assert "第一句" not in bubble.message_label.text()


def test_reply_bubble_truncates_after_eighty_characters(qapp):
    bubble = PetReplyBubble()
    text = "雨" * 81

    bubble.show_text(
        text,
        QRect(100, 100, 120, 180),
        QRect(0, 0, 1000, 800),
    )
    qapp.processEvents()

    assert bubble.message_label.text() == ("雨" * 80) + "…"
    bubble.hide()


def test_reply_bubble_auto_hides_after_configured_duration(qapp):
    bubble = PetReplyBubble(display_duration_ms=20)
    assert bubble.DISPLAY_DURATION_MS == 3000

    bubble.show_text(
        "稍后消失。",
        QRect(100, 100, 120, 180),
        QRect(0, 0, 1000, 800),
    )
    qapp.processEvents()
    assert bubble.isVisible()

    QTest.qWait(40)
    qapp.processEvents()

    assert not bubble.isVisible()


def test_reply_bubble_explicitly_restarts_hide_timer(qapp):
    bubble = PetReplyBubble()
    timer_calls = []

    class RecordingTimer:
        def stop(self):
            timer_calls.append("stop")

        def start(self):
            timer_calls.append("start")

    bubble._display_timer = RecordingTimer()

    bubble.show_text(
        "新的回复。",
        QRect(100, 100, 120, 180),
        QRect(0, 0, 1000, 800),
    )
    qapp.processEvents()

    assert timer_calls == ["stop", "start"]
    bubble.hide()


def test_old_timer_cannot_hide_a_new_reply_early(qapp):
    bubble = PetReplyBubble(display_duration_ms=90)
    anchor = QRect(100, 100, 120, 180)
    available = QRect(0, 0, 1000, 800)

    bubble.show_text("第一条", anchor, available)
    QTest.qWait(55)
    bubble.show_text("第二条", anchor, available)
    QTest.qWait(50)
    qapp.processEvents()

    assert bubble.isVisible()
    assert bubble.message_label.text() == "第二条"

    QTest.qWait(50)
    qapp.processEvents()
    assert not bubble.isVisible()


def test_hiding_reply_bubble_stops_pending_timer(qapp):
    bubble = PetReplyBubble(display_duration_ms=1000)
    bubble.show_text(
        "等待隐藏。",
        QRect(100, 100, 120, 180),
        QRect(0, 0, 1000, 800),
    )
    qapp.processEvents()
    assert bubble._display_timer.isActive()

    bubble.hide()
    qapp.processEvents()

    assert not bubble._display_timer.isActive()


def test_hidden_reply_bubble_can_be_shown_again(qapp):
    bubble = PetReplyBubble(display_duration_ms=20)
    anchor = QRect(100, 100, 120, 180)
    available = QRect(0, 0, 1000, 800)

    bubble.show_text("第一条", anchor, available)
    QTest.qWait(40)
    qapp.processEvents()
    assert not bubble.isVisible()

    bubble.show_text("第二条", anchor, available)
    qapp.processEvents()

    assert bubble.isVisible()
    assert bubble.message_label.text() == "第二条"
    bubble.hide()


def test_reply_bubble_uses_bounded_right_then_left_positioning(qapp):
    bubble = PetReplyBubble()
    available = QRect(0, 0, 1000, 800)
    left_anchor = QRect(100, 200, 140, 180)

    bubble.show_text("右侧", left_anchor, available)
    qapp.processEvents()
    assert bubble.x() == left_anchor.right() + bubble.EDGE_GAP
    assert available.contains(bubble.geometry())

    right_anchor = QRect(900, 200, 90, 180)
    bubble.show_text("左侧", right_anchor, available)
    qapp.processEvents()
    assert bubble.geometry().right() < right_anchor.left()
    assert available.contains(bubble.geometry())
    bubble.hide()


def test_action_bubble_restores_visual_state_when_shown_again(qapp):
    bubble = PetActionBubble(DEFAULT_PROFILE)
    anchor = QRect(100, 100, 120, 180)
    available = QRect(0, 0, 1000, 800)

    bubble.show_near(anchor, available)
    qapp.processEvents()
    assert bubble.isVisible()

    bubble.hide()
    bubble.setWindowOpacity(0.0)
    bubble.setEnabled(False)
    bubble.greeting_label.hide()
    bubble.relationship_label.hide()
    bubble.chat_button.hide()
    bubble.settings_button.hide()
    bubble.show_main_button.hide()

    bubble.show_near(anchor, available)
    qapp.processEvents()

    assert bubble.isVisible()
    assert bubble.windowOpacity() == 1.0
    assert bubble.isEnabled()
    assert bubble.greeting_label.isVisible()
    assert bubble.relationship_label.isVisible()
    assert bubble.chat_button.isVisible()
    assert bubble.settings_button.isVisible()
    assert bubble.show_main_button.isVisible()
    assert bubble.graphicsEffect() is None or bubble.graphicsEffect().isEnabled()
    bubble.hide()
