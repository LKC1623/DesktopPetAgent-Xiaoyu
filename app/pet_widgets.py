from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.theme import add_soft_shadow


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
            Qt.WindowType.Popup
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

    def update_profile(self, profile: Mapping[str, Any]) -> None:
        pet_name = str(profile.get("pet_name", "未命名"))
        relationship = str(profile.get("relationship", "桌面智能陪伴体"))
        self.greeting_label.setText(f"你好，我是“{pet_name}”")
        self.relationship_label.setText(relationship)
        self.adjustSize()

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
        self.activateWindow()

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
