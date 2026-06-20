import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QMessageBox

from ai.memory_manager import DEFAULT_PROFILE
from app.chat_window import ChatWindow


def test_chat_window_can_be_created_with_profile_title(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})

    assert window.windowTitle() == "和小雨聊天"
    assert window.size().width() == 480
    assert window.size().height() == 600
    assert window.history_view.isReadOnly()
    window.close()


def test_send_appends_user_emits_submission_and_enters_thinking(qapp):
    window = ChatWindow(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )
    submitted = QSignalSpy(window.message_submitted)
    window.input_edit.setPlainText("你好")

    window.send_button.click()

    history = window.history_view.toPlainText()
    assert "你：你好" in history
    assert "小雨：" not in history
    assert submitted.count() == 1
    assert submitted.at(0) == ["你好"]
    assert window.input_edit.toPlainText() == ""
    assert not window.send_button.isEnabled()
    assert window.input_edit.isEnabled()
    assert not window.thinking_label.isHidden()
    window.close()


def test_empty_input_does_not_append_messages(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    submitted = QSignalSpy(window.message_submitted)
    window.input_edit.setPlainText("  \n  ")

    window.send_button.click()

    assert window.history_view.toPlainText() == ""
    assert submitted.count() == 0
    assert window.send_button.isEnabled()
    window.close()


def test_profile_refresh_updates_title_and_thinking_text(qapp):
    window = ChatWindow(DEFAULT_PROFILE)

    window.refresh_profile(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )

    assert window.windowTitle() == "和小雨聊天"
    assert window.thinking_label.text() == "小雨正在思考..."
    window.close()


def test_second_send_while_thinking_keeps_draft_and_emits_nothing(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    submitted = QSignalSpy(window.message_submitted)
    window.input_edit.setPlainText("第一条")
    window.send_current_message()
    window.input_edit.setPlainText("等待中的草稿")

    window.send_current_message()

    assert submitted.count() == 1
    assert window.input_edit.toPlainText() == "等待中的草稿"
    assert window.history_view.message_count == 1
    window.close()


def test_assistant_reply_restores_send_and_preserves_draft(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})
    window.input_edit.setPlainText("第一条")
    window.send_current_message()
    window.input_edit.setPlainText("下一条草稿")

    window.append_assistant_message("收到啦。")

    assert "小雨：收到啦。" in window.history_view.toPlainText()
    assert window.send_button.isEnabled()
    assert window.input_edit.isEnabled()
    assert window.thinking_label.isHidden()
    assert window.input_edit.toPlainText() == "下一条草稿"
    window.close()


def test_reply_error_is_friendly_and_restores_send(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})
    window.input_edit.setPlainText("第一条")
    window.send_current_message()

    window.show_reply_error()

    assert "小雨：抱歉，我暂时无法回复，请稍后再试。" in (
        window.history_view.toPlainText()
    )
    assert window.send_button.isEnabled()
    assert window.thinking_label.isHidden()
    window.close()


def test_reply_error_accepts_controller_supplied_friendly_message(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})
    window.input_edit.setPlainText("第一条")
    window.send_current_message()

    window.show_reply_error("DeepSeek 连接提示")

    assert "小雨：DeepSeek 连接提示" in window.history_view.toPlainText()
    assert window.send_button.isEnabled()
    assert window.thinking_label.isHidden()
    window.close()


def test_enter_sends_and_shift_enter_inserts_newline(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.show()
    window.input_edit.setFocus()
    window.input_edit.setPlainText("第一行")
    window.input_edit.moveCursor(QTextCursor.MoveOperation.End)

    QTest.keyClick(
        window.input_edit,
        Qt.Key.Key_Return,
        Qt.KeyboardModifier.ShiftModifier,
    )
    window.input_edit.insertPlainText("第二行")

    assert window.history_view.toPlainText() == ""
    assert window.input_edit.toPlainText() == "第一行\n第二行"

    QTest.keyClick(window.input_edit, Qt.Key.Key_Return)

    assert "你：第一行\n第二行" in window.history_view.toPlainText()
    assert window.history_view.message_count == 1
    assert window.input_edit.toPlainText() == ""
    window.close()


def test_closing_and_reopening_preserves_runtime_history(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.input_edit.setPlainText("你好")
    window.send_button.click()
    window.append_assistant_message("你好呀。")
    previous_history = window.history_view.toPlainText()

    window.show()
    window.close()
    window.show_and_activate()

    assert window.isVisible()
    assert window.history_view.toPlainText() == previous_history
    window.close()


def test_messages_render_as_aligned_plain_text_bubbles(qapp):
    window = ChatWindow(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )
    window.input_edit.setPlainText("<b>你好</b>")

    window.send_button.click()

    window.append_assistant_message("你好呀，航。")

    assert window.history_view.message_count == 2
    user_bubble, pet_bubble = window.history_view.message_widgets
    assert user_bubble.property("role") == "user"
    assert user_bubble.sender_label.text() == "你"
    assert user_bubble.content_label.text() == "<b>你好</b>"
    assert user_bubble.content_label.textFormat() == Qt.TextFormat.PlainText
    assert pet_bubble.property("role") == "pet"
    assert pet_bubble.sender_label.text() == "小雨"
    window.close()


def test_message_history_scrolls_to_bottom(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.resize(480, 300)
    for index in range(20):
        window._append_message("你", f"第 {index} 条消息")
    window.show()
    qapp.processEvents()

    scroll_bar = window.history_view.verticalScrollBar()
    assert scroll_bar.value() == scroll_bar.maximum()
    window.close()


def test_restore_messages_displays_saved_history_in_order(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})

    window.restore_messages(
        [
            ("user", "第一问"),
            ("assistant", "第一答"),
            ("user", "第二问"),
        ]
    )

    assert window.history_view.message_count == 3
    assert window.history_view.toPlainText().splitlines() == [
        "你：第一问",
        "小雨：第一答",
        "你：第二问",
    ]
    window.close()


def test_clear_messages_removes_bubbles_and_restores_empty_state(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.restore_messages([("user", "稍后清空"), ("assistant", "好的")])

    window.clear_messages()
    qapp.processEvents()

    assert window.history_view.message_count == 0
    assert window.history_view.toPlainText() == ""
    assert not window.history_view.empty_label.isHidden()
    window.close()


def test_clear_button_emits_request_after_confirmation(qapp, monkeypatch):
    window = ChatWindow(DEFAULT_PROFILE)
    clear_requested = QSignalSpy(window.clear_history_requested)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )

    window.clear_history_button.click()

    assert clear_requested.count() == 1
    window.close()


def test_clear_button_does_not_emit_when_confirmation_is_cancelled(
    qapp,
    monkeypatch,
):
    window = ChatWindow(DEFAULT_PROFILE)
    clear_requested = QSignalSpy(window.clear_history_requested)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.No,
    )

    window.clear_history_button.click()

    assert clear_requested.count() == 0
    window.close()
