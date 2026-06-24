from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.agent.localization import AgentTextCatalog


class AgentWindow(QWidget):
    command_submitted = Signal(str)
    cancel_requested = Signal()
    confirmation_accepted = Signal(str)
    confirmation_rejected = Signal(str)
    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("agentWindow")
        self.setWindowTitle(AgentTextCatalog.WINDOW_TITLE)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.resize(680, 420)

        self.pending_confirmation_call_id = ""

        self.title_label = QLabel(AgentTextCatalog.WINDOW_TITLE)
        self.title_label.setObjectName("agentTitle")

        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("agentStatus")

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.status_label)

        self.command_input = QLineEdit()
        self.command_input.setObjectName("agentCommandInput")
        self.command_input.setPlaceholderText(AgentTextCatalog.PLACEHOLDER)
        self.command_input.returnPressed.connect(self.submit_current_command)

        self.run_button = QPushButton(AgentTextCatalog.RUN_BUTTON)
        self.run_button.setObjectName("agentRunButton")
        self.run_button.clicked.connect(self.submit_current_command)

        self.cancel_button = QPushButton(AgentTextCatalog.CANCEL_BUTTON)
        self.cancel_button.setObjectName("agentCancelButton")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_requested.emit)

        command_layout = QHBoxLayout()
        command_layout.setContentsMargins(0, 0, 0, 0)
        command_layout.setSpacing(8)
        command_layout.addWidget(self.command_input, 1)
        command_layout.addWidget(self.run_button)
        command_layout.addWidget(self.cancel_button)

        self.result_view = QPlainTextEdit()
        self.result_view.setObjectName("agentResultView")
        self.result_view.setReadOnly(True)

        self.confirmation_panel = QFrame()
        self.confirmation_panel.setObjectName("agentConfirmationPanel")
        self.confirmation_label = QLabel()
        self.confirmation_label.setObjectName("agentConfirmationLabel")
        self.confirmation_label.setWordWrap(True)
        self.confirm_button = QPushButton(AgentTextCatalog.CONFIRM_BUTTON)
        self.confirm_button.setObjectName("agentConfirmButton")
        self.confirm_button.clicked.connect(self._accept_confirmation)
        self.reject_button = QPushButton(AgentTextCatalog.REJECT_BUTTON)
        self.reject_button.setObjectName("agentRejectButton")
        self.reject_button.clicked.connect(self._reject_confirmation)

        confirmation_buttons = QHBoxLayout()
        confirmation_buttons.setContentsMargins(0, 0, 0, 0)
        confirmation_buttons.addStretch()
        confirmation_buttons.addWidget(self.reject_button)
        confirmation_buttons.addWidget(self.confirm_button)

        confirmation_layout = QVBoxLayout(self.confirmation_panel)
        confirmation_layout.setContentsMargins(12, 10, 12, 10)
        confirmation_layout.addWidget(self.confirmation_label)
        confirmation_layout.addLayout(confirmation_buttons)
        self.confirmation_panel.hide()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)
        layout.addLayout(header_layout)
        layout.addLayout(command_layout)
        layout.addWidget(self.result_view, 1)
        layout.addWidget(self.confirmation_panel)

    def submit_current_command(self) -> None:
        if not self.run_button.isEnabled():
            return
        command = self.command_input.text().strip()
        if not command:
            return
        self.command_submitted.emit(command)

    def set_status(self, status: str) -> None:
        self.status_label.setText(status)

    def set_running(self, running: bool) -> None:
        self.command_input.setEnabled(not running)
        self.run_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)
        if running:
            self.set_status(AgentTextCatalog.RUNNING_STATUS)
        else:
            self.clear_confirmation()

    def show_result(self, summary: str) -> None:
        self.set_running(False)
        self.set_status(AgentTextCatalog.COMPLETED_STATUS)
        self.result_view.setPlainText(summary)

    def show_error(self, summary: str) -> None:
        self.set_running(False)
        self.set_status(AgentTextCatalog.ERROR_STATUS)
        self.result_view.setPlainText(summary)

    def show_cancelled(self, summary: str) -> None:
        self.set_running(False)
        self.set_status(AgentTextCatalog.CANCELLED_STATUS)
        self.result_view.setPlainText(summary)

    def show_confirmation(self, call_id: str, tool_name: str, summary: str) -> None:
        self.pending_confirmation_call_id = call_id
        self.command_input.setEnabled(False)
        self.run_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.set_status("等待确认")
        self.confirmation_label.setText(f"{tool_name}: {summary}")
        self.confirmation_panel.show()

    def clear_confirmation(self) -> None:
        self.pending_confirmation_call_id = ""
        self.confirmation_label.clear()
        self.confirmation_panel.hide()

    def show_and_focus(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.command_input.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.closed.emit()
        self.hide()
        event.ignore()

    def _accept_confirmation(self) -> None:
        if not self.pending_confirmation_call_id:
            return
        self.confirmation_accepted.emit(self.pending_confirmation_call_id)

    def _reject_confirmation(self) -> None:
        if not self.pending_confirmation_call_id:
            return
        self.confirmation_rejected.emit(self.pending_confirmation_call_id)
