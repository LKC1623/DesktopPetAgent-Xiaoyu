from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class QuickChatLineEdit(QLineEdit):
    escape_requested = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.escape_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class QuickChatWindow(QWidget):
    """Small persistent input surface that delegates every submitted message."""

    message_submitted = Signal(str)

    def __init__(
        self,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("quickChatWindow")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setFixedSize(620, 120)

        self._profile = dict(profile)
        self._request_in_flight = False

        self.title_label = QLabel()
        self.title_label.setObjectName("quickChatTitle")
        self.status_label = QLabel()
        self.status_label.setObjectName("quickChatStatus")
        self.status_label.hide()

        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(10)
        title_layout.addWidget(self.title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.status_label)

        self.input_edit = QuickChatLineEdit()
        self.input_edit.setObjectName("quickChatInput")
        self.input_edit.setClearButtonEnabled(True)
        self.input_edit.returnPressed.connect(self.submit_current_message)
        self.input_edit.escape_requested.connect(self.hide)

        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("quickChatSendButton")
        self.send_button.setProperty("role", "primary")
        self.send_button.setMinimumWidth(72)
        self.send_button.clicked.connect(self.submit_current_message)

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setSpacing(10)
        input_layout.addWidget(self.input_edit, 1)
        input_layout.addWidget(self.send_button)

        card = QFrame()
        card.setObjectName("quickChatCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 13, 14, 14)
        card_layout.setSpacing(8)
        card_layout.addLayout(title_layout)
        card_layout.addLayout(input_layout)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(card)

        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        pet_name = self._pet_name
        self.setWindowTitle(f"{pet_name} Quick Chat")
        self.title_label.setText(f"{pet_name} Quick Chat")
        self.input_edit.setPlaceholderText(f"问{pet_name}点什么…")
        self.status_label.setText(f"{pet_name}正在思考中…")

    def set_request_in_flight(self, in_flight: bool) -> None:
        self._request_in_flight = bool(in_flight)
        self.send_button.setEnabled(not self._request_in_flight)
        self.status_label.setVisible(self._request_in_flight)
        if not self._request_in_flight and self.isVisible():
            self.input_edit.setFocus(Qt.FocusReason.OtherFocusReason)

    def show_and_focus(self) -> None:
        self._position_on_current_screen()
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_edit.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def submit_current_message(self) -> None:
        if self._request_in_flight:
            return
        text = self.input_edit.text().strip()
        if not text:
            return
        self.message_submitted.emit(text)
        self.input_edit.clear()

    @property
    def _pet_name(self) -> str:
        return str(self._profile.get("pet_name") or "未命名")

    def _position_on_current_screen(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos())
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        x = available.left() + (available.width() - self.width()) // 2
        y = available.top() + max(36, int(available.height() * 0.16))
        maximum_x = available.right() - self.width() + 1
        maximum_y = available.bottom() - self.height() + 1
        x = max(available.left(), min(x, maximum_x))
        y = max(available.top(), min(y, maximum_y))
        self.move(x, y)
