from __future__ import annotations

from typing import Any, Mapping

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.theme import ThemedBackgroundWidget, add_soft_shadow
from app.ui_preferences import DEFAULT_UI_PREFERENCES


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


class MessageBubble(QFrame):
    """One plain-text chat message with a sender label."""

    def __init__(
        self,
        sender: str,
        message: str,
        role: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("messageBubble")
        self.setProperty("role", role)
        self.setMaximumWidth(340)

        self.sender_label = QLabel(sender)
        self.sender_label.setObjectName("messageSender")
        self.sender_label.setTextFormat(Qt.TextFormat.PlainText)
        self.content_label = QLabel(message)
        self.content_label.setObjectName("messageContent")
        self.content_label.setTextFormat(Qt.TextFormat.PlainText)
        self.content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.content_label.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 10)
        layout.setSpacing(4)
        layout.addWidget(self.sender_label)
        layout.addWidget(self.content_label)


class ChatHistoryView(QScrollArea):
    """Scrollable message list with a small QTextEdit-compatible surface."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("chatHistoryView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.message_widgets: list[MessageBubble] = []
        self.message_rows: list[QWidget] = []

        self._content = QWidget()
        self._content.setObjectName("chatHistoryContent")
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(16, 18, 16, 18)
        self._layout.setSpacing(12)
        self._layout.addStretch()
        self.setWidget(self._content)

        self.empty_label = QLabel("还没有消息")
        self.empty_label.setProperty("muted", True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._layout.insertWidget(0, self.empty_label)

    @property
    def message_count(self) -> int:
        return len(self.message_widgets)

    def append_message(self, sender: str, message: str, role: str) -> None:
        self.empty_label.hide()
        bubble = MessageBubble(sender, message, role, self._content)
        row = QWidget(self._content)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        if role == "user":
            row_layout.addStretch()
            row_layout.addWidget(bubble)
        else:
            row_layout.addWidget(bubble)
            row_layout.addStretch()
        self._layout.insertWidget(self._layout.count() - 1, row)
        self.message_widgets.append(bubble)
        self.message_rows.append(row)
        QTimer.singleShot(0, self, self.scroll_to_bottom)

    def clear_messages(self) -> None:
        for row in self.message_rows:
            self._layout.removeWidget(row)
            row.deleteLater()
        self.message_rows.clear()
        self.message_widgets.clear()
        self.empty_label.show()

    def scroll_to_bottom(self) -> None:
        scroll_bar = self.verticalScrollBar()
        scroll_bar.setValue(scroll_bar.maximum())

    def toPlainText(self) -> str:
        return "\n".join(
            f"{bubble.sender_label.text()}：{bubble.content_label.text()}"
            for bubble in self.message_widgets
        )

    @staticmethod
    def isReadOnly() -> bool:
        return True


class ChatWindow(QWidget):
    """In-memory chat presentation that delegates reply generation."""

    message_submitted = Signal(str)
    clear_history_requested = Signal()
    FRIENDLY_ERROR_MESSAGE = "抱歉，我暂时无法回复，请稍后再试。"

    def __init__(
        self,
        profile: Mapping[str, Any],
        ui_preferences: Mapping[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("chatWindow")
        self._profile = dict(profile)
        self._ui_preferences = {
            **DEFAULT_UI_PREFERENCES,
            **dict(ui_preferences or {}),
        }
        self._request_in_flight = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        self.conversation_title_label = QLabel()
        self.conversation_title_label.setObjectName("chatConversationTitle")
        self.relationship_label = QLabel()
        self.relationship_label.setProperty("muted", True)
        self.thinking_label = QLabel()
        self.thinking_label.setProperty("muted", True)
        self.thinking_label.hide()

        self.clear_history_button = QPushButton("清空聊天")
        self.clear_history_button.setObjectName("chatClearHistoryButton")
        self.clear_history_button.setToolTip("清空本地聊天记录")
        self.clear_history_button.clicked.connect(self._confirm_clear_history)

        header = QFrame()
        header.setObjectName("chatHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(18, 12, 18, 12)
        header_layout.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(10)
        title_row.addWidget(self.conversation_title_label)
        title_row.addStretch()
        title_row.addWidget(self.clear_history_button)
        header_layout.addLayout(title_row)
        header_layout.addWidget(self.relationship_label)
        header_layout.addWidget(self.thinking_label)

        self.history_view = ChatHistoryView()

        self.input_edit = ChatInputEdit()
        self.input_edit.setObjectName("chatInputEdit")
        self.input_edit.setPlaceholderText("输入消息，Enter 发送，Shift+Enter 换行")
        self.input_edit.setMinimumHeight(76)
        self.input_edit.setMaximumHeight(112)

        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("chatSendButton")
        self.send_button.setProperty("role", "primary")
        self.send_button.setMinimumWidth(76)
        self.send_button.clicked.connect(self.send_current_message)
        self.input_edit.send_requested.connect(self.send_current_message)

        composer = QFrame()
        composer.setObjectName("chatComposer")
        composer.setProperty("card", True)
        add_soft_shadow(composer, blur_radius=22, y_offset=5)
        composer_layout = QHBoxLayout(composer)
        composer_layout.setContentsMargins(10, 10, 10, 10)
        composer_layout.setSpacing(9)
        composer_layout.addWidget(self.input_edit, 1)
        composer_layout.addWidget(
            self.send_button,
            alignment=Qt.AlignmentFlag.AlignBottom,
        )

        self.background_widget = ThemedBackgroundWidget(self._ui_preferences)
        background_layout = QVBoxLayout(self.background_widget)
        background_layout.setContentsMargins(0, 0, 0, 14)
        background_layout.setSpacing(0)
        background_layout.addWidget(header)
        background_layout.addWidget(self.history_view, 1)
        composer_wrapper = QWidget()
        composer_wrapper_layout = QVBoxLayout(composer_wrapper)
        composer_wrapper_layout.setContentsMargins(14, 8, 14, 0)
        composer_wrapper_layout.addWidget(composer)
        background_layout.addWidget(composer_wrapper)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.background_widget)

        self.resize(480, 600)
        self.refresh_profile(self._profile)

    def refresh_profile(self, profile: Mapping[str, Any]) -> None:
        self._profile = dict(profile)
        title = f"和{self._pet_name}聊天"
        self.setWindowTitle(title)
        self.conversation_title_label.setText(title)
        self.relationship_label.setText(
            str(self._profile.get("relationship") or "桌面智能陪伴体")
        )
        self.thinking_label.setText(f"{self._pet_name}正在思考...")
        for bubble in self.history_view.message_widgets:
            if bubble.property("role") == "pet":
                bubble.sender_label.setText(self._pet_name)

    def refresh_ui_preferences(self, preferences: Mapping[str, Any]) -> None:
        self._ui_preferences = dict(preferences)
        self.background_widget.update_preferences(self._ui_preferences)

    def show_and_activate(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_edit.setFocus()

    def send_current_message(self) -> None:
        if self._request_in_flight:
            return
        user_text = self.input_edit.toPlainText().strip()
        if not user_text:
            return

        self._append_message("你", user_text)
        self.input_edit.clear()
        self.set_request_in_flight(True)
        self.message_submitted.emit(user_text)
        self.input_edit.setFocus()

    def set_request_in_flight(self, in_flight: bool) -> None:
        self._request_in_flight = in_flight
        self.send_button.setEnabled(not in_flight)
        self.send_button.setText("发送中" if in_flight else "发送")
        self.thinking_label.setVisible(in_flight)
        self.clear_history_button.setEnabled(not in_flight)

    def append_assistant_message(self, message: str) -> None:
        self._append_message(self._pet_name, message)
        self.set_request_in_flight(False)
        self.input_edit.setFocus()

    def append_user_message(self, message: str) -> None:
        if isinstance(message, str) and message.strip():
            self._append_message("你", message.strip())

    def show_reply_error(self, message: str | None = None) -> None:
        self.append_assistant_message(message or self.FRIENDLY_ERROR_MESSAGE)

    def restore_messages(self, messages: list[tuple[str, str]]) -> None:
        self.clear_messages()
        for role, content in messages:
            if role == "user" and isinstance(content, str) and content.strip():
                self._append_message("你", content.strip())
            elif (
                role == "assistant"
                and isinstance(content, str)
                and content.strip()
            ):
                self._append_message(self._pet_name, content.strip())

    def clear_messages(self) -> None:
        self.history_view.clear_messages()

    def _confirm_clear_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "清空聊天",
            "确定要清空本地聊天记录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.clear_history_requested.emit()

    @property
    def _pet_name(self) -> str:
        return str(self._profile.get("pet_name") or "未命名")

    def _append_message(self, sender: str, message: str) -> None:
        role = "user" if sender == "你" else "pet"
        self.history_view.append_message(sender, message, role)
