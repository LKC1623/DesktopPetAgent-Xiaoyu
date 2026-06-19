from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class ChatInputEdit(QPlainTextEdit):
    """Multiline input where Enter sends and Shift+Enter inserts a newline."""

    send_requested = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        has_shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if is_enter and not has_shift:
            self.send_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class ChatWindow(QWidget):
    """Basic in-memory chat UI with deterministic V1.3 mock replies."""

    def __init__(
        self,
        profile: Mapping[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._profile = dict(profile)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        self.history_view = QTextEdit()
        self.history_view.setObjectName("chatHistoryView")
        self.history_view.setReadOnly(True)
        self.history_view.setPlaceholderText("聊天记录会显示在这里")

        self.input_edit = ChatInputEdit()
        self.input_edit.setObjectName("chatInputEdit")
        self.input_edit.setPlaceholderText("输入消息，Enter 发送，Shift+Enter 换行")
        self.input_edit.setMinimumHeight(88)
        self.input_edit.setMaximumHeight(120)

        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("chatSendButton")
        self.send_button.setMinimumWidth(72)
        self.send_button.clicked.connect(self.send_current_message)
        self.input_edit.send_requested.connect(self.send_current_message)

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setSpacing(8)
        input_layout.addWidget(self.input_edit, 1)
        input_layout.addWidget(
            self.send_button,
            alignment=Qt.AlignmentFlag.AlignBottom,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        layout.addWidget(self.history_view, 1)
        layout.addLayout(input_layout)

        self.resize(420, 520)
        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        self.setWindowTitle(f"和{self._pet_name}聊天")

    def show_and_activate(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_edit.setFocus()

    def send_current_message(self) -> None:
        user_text = self.input_edit.toPlainText().strip()
        if not user_text:
            return

        self._append_message("你", user_text)
        self.input_edit.clear()
        self._append_message(self._pet_name, self.generate_mock_reply(user_text))
        self.input_edit.setFocus()

    def generate_mock_reply(self, user_text: str) -> str:
        if "你好" in user_text:
            return f"你好呀，{self._user_name}。"
        if "设置" in user_text:
            return "可以从我的气泡或者右键菜单打开设置。"
        if "你是谁" in user_text:
            return f"我是{self._pet_name}，你的桌面智能陪伴体。"
        return (
            f"我收到啦，{self._user_name}。"
            "真正的大模型对话会在后续版本接入。"
        )

    @property
    def _pet_name(self) -> str:
        return str(self._profile.get("pet_name") or "未命名")

    @property
    def _user_name(self) -> str:
        return str(self._profile.get("user_name") or "张先生")

    def _append_message(self, sender: str, message: str) -> None:
        cursor = self.history_view.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.history_view.document().isEmpty():
            cursor.insertBlock()
        cursor.insertText(f"{sender}：{message}")
        self.history_view.setTextCursor(cursor)
        scroll_bar = self.history_view.verticalScrollBar()
        scroll_bar.setValue(scroll_bar.maximum())
