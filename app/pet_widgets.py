from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import QRect, QTimer, Qt, Signal
from PySide6.QtGui import QHideEvent, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.theme import add_soft_shadow, resolve_reply_bubble_theme


class PetNameBadge(QFrame):
    """Small hover badge showing online state and the current pet name."""

    def __init__(
        self,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("petNameBadge")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        add_soft_shadow(self, blur_radius=18, y_offset=4)

        status_dot = QLabel()
        status_dot.setObjectName("statusDot")
        status_dot.setFixedSize(8, 8)
        self.name_label = QLabel()
        self.name_label.setMaximumWidth(120)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(6)
        layout.addWidget(status_dot)
        layout.addWidget(self.name_label)
        self.update_profile(profile)

    def update_profile(self, profile: Mapping[str, Any]) -> None:
        pet_name = str(profile.get("pet_name", "未命名"))
        elided_name = self.name_label.fontMetrics().elidedText(
            pet_name,
            Qt.TextElideMode.ElideRight,
            self.name_label.maximumWidth(),
        )
        self.name_label.setText(elided_name)
        tooltip = f"桌宠名：{pet_name}"
        self.setToolTip(tooltip)
        self.name_label.setToolTip(tooltip)
        self.adjustSize()


class PetActionBubble(QFrame):
    """Popup with profile context and the primary desktop-pet actions."""

    chat_requested = Signal()
    settings_requested = Signal()
    show_main_requested = Signal()

    EDGE_GAP = 12

    def __init__(
        self,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(parent, flags)
        self.setObjectName("petActionBubble")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(230)
        add_soft_shadow(self, blur_radius=26, y_offset=7)

        self.greeting_label = QLabel()
        self.greeting_label.setObjectName("greetingLabel")
        self.relationship_label = QLabel()
        self.relationship_label.setObjectName("relationshipLabel")
        self.relationship_label.setWordWrap(True)
        self.chat_button = QPushButton("聊天")
        self.chat_button.setProperty("role", "primary")
        self.settings_button = QPushButton("设置")
        self.show_main_button = QPushButton("打开控制面板")
        self.chat_button.clicked.connect(self._request_chat)
        self.settings_button.clicked.connect(self._request_settings)
        self.show_main_button.clicked.connect(self._request_show_main)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(self.greeting_label)
        layout.addWidget(self.relationship_label)
        layout.addSpacing(2)
        layout.addWidget(self.chat_button)
        layout.addWidget(self.settings_button)
        layout.addWidget(self.show_main_button)
        self.update_profile(profile)

    def reset_visual_state(self) -> None:
        self.setWindowOpacity(1.0)
        self.setEnabled(True)
        effect = self.graphicsEffect()
        if effect is not None:
            effect.setEnabled(True)
        for widget in (
            self.greeting_label,
            self.relationship_label,
            self.chat_button,
            self.settings_button,
            self.show_main_button,
        ):
            widget.setVisible(True)
            widget.setEnabled(True)
            widget.updateGeometry()
            widget.update()
        self.adjustSize()
        self.updateGeometry()
        self.update()

    def update_profile(self, profile: Mapping[str, Any]) -> None:
        pet_name = str(profile.get("pet_name", "未命名"))
        relationship = str(profile.get("relationship", "桌面智能陪伴体"))
        self.greeting_label.setText(f"你好，我是“{pet_name}”")
        self.relationship_label.setText(relationship)
        self.adjustSize()

    def show_near(self, anchor: QRect, available: QRect) -> None:
        self.reset_visual_state()
        self.adjustSize()
        right_x = anchor.right() + self.EDGE_GAP
        if right_x + self.width() - 1 <= available.right():
            x = right_x
        else:
            x = anchor.left() - self.EDGE_GAP - self.width()

        maximum_x = available.right() - self.width() + 1
        maximum_y = available.bottom() - self.height() + 1
        x = max(available.left(), min(x, maximum_x))
        preferred_y = anchor.center().y() - self.height() // 2
        y = max(available.top(), min(preferred_y, maximum_y))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.repaint()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
            return
        super().keyPressEvent(event)

    def _request_settings(self) -> None:
        self.hide()
        self.settings_requested.emit()

    def _request_chat(self) -> None:
        self.hide()
        self.chat_requested.emit()

    def _request_show_main(self) -> None:
        self.hide()
        self.show_main_requested.emit()


class PetReplyBubble(QFrame):
    """Short-lived read-only feedback shown beside the desktop pet."""

    EDGE_GAP = 12
    MAX_TEXT_LENGTH = 80
    DISPLAY_DURATION_MS = 3000

    def __init__(
        self,
        text: str | QWidget = "",
        parent: QWidget | None = None,
        display_duration_ms: int = DISPLAY_DURATION_MS,
        theme_name: str = "teal",
    ) -> None:
        if isinstance(text, QWidget) and parent is None:
            parent = text
            text = ""
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(parent, flags)
        self.setObjectName("petReplyBubble")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedWidth(280)

        self.theme_name, palette = resolve_reply_bubble_theme(theme_name)
        self.setStyleSheet(
            "QFrame#petReplyBubble {"
            "background: transparent;"
            "border: none;"
            "}"
            "QFrame#replyBubbleCard {"
            f"background-color: {palette['background']};"
            f"border: 1px solid {palette['border']};"
            "border-radius: 18px;"
            "}"
            "QLabel#replyBubbleText {"
            f"color: {palette['text']};"
            "font-size: 15px;"
            "font-weight: 500;"
            "background: transparent;"
            "border: none;"
            "}"
        )

        self.card = QFrame(self)
        self.card.setObjectName("replyBubbleCard")
        self.card.setFixedWidth(260)
        add_soft_shadow(self.card, blur_radius=20, y_offset=5)

        self.message_label = QLabel(self.card)
        self.message_label.setObjectName("replyBubbleText")
        self.message_label.setTextFormat(Qt.TextFormat.PlainText)
        self.message_label.setWordWrap(True)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(16, 13, 16, 13)
        card_layout.addWidget(self.message_label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.card)

        self._display_timer = QTimer(self)
        self._display_timer.setSingleShot(True)
        self._display_timer.setInterval(max(1, int(display_duration_ms)))
        self._auto_hide_callback = None
        self._display_timer.timeout.connect(self._handle_auto_hide_timeout)
        if text:
            self.set_message(str(text))

    @classmethod
    def truncate_text(cls, text: str) -> str:
        normalized = str(text).strip()
        if len(normalized) <= cls.MAX_TEXT_LENGTH:
            return normalized
        return normalized[: cls.MAX_TEXT_LENGTH] + "…"

    def set_message(self, text: str) -> None:
        display_text = self.truncate_text(text)
        self.message_label.setText(display_text)
        self.message_label.adjustSize()
        self.message_label.updateGeometry()
        self.card.adjustSize()
        self.card.updateGeometry()
        self.adjustSize()
        self.updateGeometry()
        self.update()
        self.repaint()

    def show_text(self, text: str, anchor: QRect, available: QRect) -> None:
        self._display_timer.stop()
        self._auto_hide_callback = None
        self.set_message(text)
        if not self.message_label.text():
            self.hide()
            return
        self.show_near(anchor, available)
        self._display_timer.start()

    def start_auto_hide(
        self,
        display_duration_ms: int | None = None,
        on_hidden=None,
    ) -> None:
        self._display_timer.stop()
        if display_duration_ms is not None:
            self._display_timer.setInterval(max(1, int(display_duration_ms)))
        self._auto_hide_callback = on_hidden
        self._display_timer.start()

    def stop_auto_hide(self) -> None:
        self._display_timer.stop()
        self._auto_hide_callback = None

    def _handle_auto_hide_timeout(self) -> None:
        callback = self._auto_hide_callback
        self._auto_hide_callback = None
        if callback is not None:
            callback()
            return
        self.hide()

    def hideEvent(self, event: QHideEvent) -> None:
        self._display_timer.stop()
        super().hideEvent(event)

    def show_near(self, anchor: QRect, available: QRect) -> None:
        self.adjustSize()
        right_x = anchor.right() + self.EDGE_GAP
        if right_x + self.width() - 1 <= available.right():
            x = right_x
        else:
            x = anchor.left() - self.EDGE_GAP - self.width()

        maximum_x = available.right() - self.width() + 1
        maximum_y = available.bottom() - self.height() + 1
        x = max(available.left(), min(x, maximum_x))
        preferred_y = anchor.center().y() - self.height() // 2
        y = max(available.top(), min(preferred_y, maximum_y))
        self.move(x, y)
        self.show()
        self.raise_()
        self.update()
        self.repaint()
