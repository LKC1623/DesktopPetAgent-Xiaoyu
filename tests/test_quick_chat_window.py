from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy, QTest

from ai.memory_manager import DEFAULT_PROFILE
from app.quick_chat_window import QuickChatWindow


def build_window(pet_name="小雨"):
    return QuickChatWindow({**DEFAULT_PROFILE, "pet_name": pet_name})


def test_quick_chat_starts_hidden_with_tool_window_flags(qapp):
    window = build_window()

    assert not window.isVisible()
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.windowFlags() & Qt.WindowType.Tool
    assert window.size().width() == 620
    assert window.size().height() == 120
    window.close()


def test_show_and_focus_makes_window_visible_and_focuses_input(qapp):
    window = build_window()

    window.show_and_focus()
    qapp.processEvents()

    assert window.isVisible()
    assert window.input_edit.hasFocus()
    window.close()


def test_closing_after_show_does_not_leave_deleted_input_focus_callback(qapp):
    window = build_window()
    window.show_and_focus()

    window.close()
    qapp.processEvents()


def test_enter_emits_trimmed_message_clears_input_and_stays_visible(qapp):
    window = build_window()
    submitted = QSignalSpy(window.message_submitted)
    window.show_and_focus()
    window.input_edit.setText("  你好小雨  ")

    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)
    qapp.processEvents()

    assert submitted.count() == 1
    assert submitted.at(0) == ["你好小雨"]
    assert window.input_edit.text() == ""
    assert window.isVisible()
    window.close()


def test_send_button_uses_same_submission_path(qapp):
    window = build_window()
    submitted = QSignalSpy(window.message_submitted)
    window.show_and_focus()
    window.input_edit.setText("按钮发送")

    window.send_button.click()

    assert submitted.count() == 1
    assert submitted.at(0) == ["按钮发送"]
    assert window.isVisible()
    window.close()


def test_blank_input_does_not_emit_or_hide(qapp):
    window = build_window()
    submitted = QSignalSpy(window.message_submitted)
    window.show_and_focus()
    window.input_edit.setText("   ")

    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)

    assert submitted.count() == 0
    assert window.isVisible()
    window.close()


def test_escape_hides_window_without_clearing_draft(qapp):
    window = build_window()
    window.show_and_focus()
    window.input_edit.setText("保留这段草稿")

    QTest.keyClick(window.input_edit, Qt.Key.Key_Escape)
    qapp.processEvents()

    assert not window.isVisible()
    assert window.input_edit.text() == "保留这段草稿"

    window.show_and_focus()
    qapp.processEvents()
    assert window.input_edit.text() == "保留这段草稿"
    window.close()


def test_busy_state_keeps_input_editable_but_blocks_enter_and_button(qapp):
    window = build_window()
    submitted = QSignalSpy(window.message_submitted)
    window.show_and_focus()
    window.set_request_in_flight(True)
    window.input_edit.setText("等待时编辑的草稿")

    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)

    assert window.input_edit.isEnabled()
    assert not window.send_button.isEnabled()
    assert not window.status_label.isHidden()
    assert window.status_label.text() == "小雨正在思考中…"
    assert submitted.count() == 0
    assert window.input_edit.text() == "等待时编辑的草稿"
    assert window.isVisible()
    window.close()


def test_leaving_busy_state_restores_send_and_preserves_draft(qapp):
    window = build_window()
    window.show_and_focus()
    window.set_request_in_flight(True)
    window.input_edit.setText("下一条问题")

    window.set_request_in_flight(False)
    qapp.processEvents()

    assert window.send_button.isEnabled()
    assert window.input_edit.isEnabled()
    assert window.status_label.isHidden()
    assert window.input_edit.text() == "下一条问题"
    assert window.isVisible()
    assert window.input_edit.hasFocus()
    window.close()


def test_profile_refresh_updates_name_dependent_text(qapp):
    window = build_window("未命名")
    window.set_request_in_flight(True)

    window.refresh_profile({**DEFAULT_PROFILE, "pet_name": "小雨"})

    assert window.title_label.text() == "小雨 Quick Chat"
    assert window.input_edit.placeholderText() == "问小雨点什么…"
    assert window.status_label.text() == "小雨正在思考中…"
    window.close()


def test_show_position_is_inside_available_screen(qapp):
    window = build_window()

    window.show_and_focus()
    qapp.processEvents()

    screen = window.screen()
    available = screen.availableGeometry()
    assert available.contains(window.frameGeometry().topLeft())
    assert available.contains(window.frameGeometry().bottomRight())
    window.close()
