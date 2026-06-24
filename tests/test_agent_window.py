from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from app.agent.window import AgentWindow


def test_agent_window_uses_command_signal_not_chat_signal(qapp):
    window = AgentWindow()

    assert hasattr(window, "command_submitted")
    assert not hasattr(window, "message_submitted")


def test_enter_submits_trimmed_command_once(qapp):
    window = AgentWindow()
    commands: list[str] = []
    window.command_submitted.connect(commands.append)

    window.command_input.setText("  /time  ")
    QTest.keyClick(window.command_input, Qt.Key.Key_Return)

    assert commands == ["/time"]


def test_blank_command_is_ignored(qapp):
    window = AgentWindow()
    commands: list[str] = []
    window.command_submitted.connect(commands.append)

    window.command_input.setText("   ")
    window.submit_current_command()

    assert commands == []


def test_running_state_blocks_duplicate_run_and_restores_after_result(qapp):
    window = AgentWindow()

    window.set_running(True)

    assert window.command_input.isEnabled() is False
    assert window.run_button.isEnabled() is False
    assert window.cancel_button.isEnabled() is True

    window.show_result("ok")

    assert window.command_input.isEnabled() is True
    assert window.run_button.isEnabled() is True
    assert window.cancel_button.isEnabled() is False
    assert window.status_label.text() == "Completed"
    assert window.result_view.toPlainText() == "ok"


def test_error_and_cancelled_states_restore_input(qapp):
    window = AgentWindow()

    window.set_running(True)
    window.show_error("failed safely")

    assert window.command_input.isEnabled() is True
    assert window.run_button.isEnabled() is True
    assert window.cancel_button.isEnabled() is False
    assert window.status_label.text() == "Error"
    assert window.result_view.toPlainText() == "failed safely"

    window.set_running(True)
    window.show_cancelled("cancelled")

    assert window.command_input.isEnabled() is True
    assert window.run_button.isEnabled() is True
    assert window.cancel_button.isEnabled() is False
    assert window.status_label.text() == "Cancelled"


def test_cancel_button_emits_cancel_request(qapp):
    window = AgentWindow()
    cancelled: list[bool] = []
    window.cancel_requested.connect(lambda: cancelled.append(True))

    window.set_running(True)
    window.cancel_button.click()

    assert cancelled == [True]


def test_confirmation_buttons_emit_exact_call_id(qapp):
    window = AgentWindow()
    accepted: list[str] = []
    rejected: list[str] = []
    window.confirmation_accepted.connect(accepted.append)
    window.confirmation_rejected.connect(rejected.append)

    window.show_confirmation("call-7", "side", "Needs approval")
    window.confirm_button.click()
    window.show_confirmation("call-8", "side", "Needs approval")
    window.reject_button.click()

    assert accepted == ["call-7"]
    assert rejected == ["call-8"]


def test_close_window_does_not_quit_application(qapp):
    window = AgentWindow()
    quit_requested: list[bool] = []
    qapp.aboutToQuit.connect(lambda: quit_requested.append(True))

    window.show()
    window.close()

    assert quit_requested == []
