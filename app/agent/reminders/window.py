from __future__ import annotations

from collections import deque

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from app.agent.reminders.models import AgentReminder


class ReminderPopup(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("reminderPopup")
        self.setWindowTitle("小雨提醒")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self._queue: deque[AgentReminder] = deque()
        self._current: AgentReminder | None = None

        self.title_label = QLabel("小雨提醒你")
        self.title_label.setObjectName("reminderTitle")
        self.message_label = QLabel()
        self.message_label.setObjectName("reminderMessage")
        self.message_label.setWordWrap(True)
        self.due_label = QLabel()
        self.due_label.setObjectName("reminderDueTime")
        self.ack_button = QPushButton("知道了")
        self.ack_button.setObjectName("reminderAckButton")
        self.ack_button.clicked.connect(self._acknowledge_current)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        layout.addWidget(self.due_label)
        layout.addWidget(self.ack_button)
        self.resize(360, 180)

    @property
    def pending_count(self) -> int:
        return len(self._queue) + (1 if self._current is not None else 0)

    def enqueue_reminder(self, reminder: AgentReminder) -> None:
        self._queue.append(reminder)
        if self._current is None:
            self._show_next()

    def close_all(self) -> None:
        self._queue.clear()
        self._current = None
        self.hide()

    def _acknowledge_current(self) -> None:
        self._current = None
        self._show_next()

    def _show_next(self) -> None:
        if not self._queue:
            self._current = None
            self.hide()
            return
        self._current = self._queue.popleft()
        self.message_label.setText(self._current.message)
        self.due_label.setText(f"原定时间：{_format_local_time(self._current.due_at_utc)}")
        self.show()
        self.raise_()


def _format_local_time(value) -> str:
    local_value = value.astimezone()
    return (
        f"{local_value.year}年{local_value.month}月{local_value.day}日 "
        f"{local_value.hour:02d}:{local_value.minute:02d}"
    )
