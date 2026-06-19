import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest

from ai.memory_manager import DEFAULT_PROFILE
from app.chat_window import ChatWindow


def test_chat_window_can_be_created_with_profile_title(qapp):
    window = ChatWindow({**DEFAULT_PROFILE, "pet_name": "小雨"})

    assert window.windowTitle() == "和小雨聊天"
    assert window.size().width() == 420
    assert window.size().height() == 520
    assert window.history_view.isReadOnly()
    window.close()


def test_send_appends_user_and_mock_reply_then_clears_input(qapp):
    window = ChatWindow(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )
    window.input_edit.setPlainText("你好")

    window.send_button.click()

    history = window.history_view.toPlainText()
    assert "你：你好" in history
    assert "小雨：你好呀，航。" in history
    assert window.input_edit.toPlainText() == ""
    window.close()


def test_empty_input_does_not_append_messages(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.input_edit.setPlainText("  \n  ")

    window.send_button.click()

    assert window.history_view.toPlainText() == ""
    window.close()


@pytest.mark.parametrize(
    ("user_text", "expected"),
    [
        ("设置在哪里", "可以从我的气泡或者右键菜单打开设置。"),
        ("你是谁", "我是小雨，你的桌面智能陪伴体。"),
        ("今天学习 Python", "我收到啦，航。真正的大模型对话会在后续版本接入。"),
    ],
)
def test_generate_mock_reply_rules(qapp, user_text, expected):
    window = ChatWindow(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )

    assert window.generate_mock_reply(user_text) == expected
    window.close()


def test_profile_refresh_updates_title_and_future_reply(qapp):
    window = ChatWindow(DEFAULT_PROFILE)

    window.refresh_profile(
        {**DEFAULT_PROFILE, "pet_name": "小雨", "user_name": "航"}
    )
    window.input_edit.setPlainText("收到吗")
    window.send_button.click()

    assert window.windowTitle() == "和小雨聊天"
    assert (
        "小雨：我收到啦，航。真正的大模型对话会在后续版本接入。"
        in window.history_view.toPlainText()
    )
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
    assert window.input_edit.toPlainText() == ""
    window.close()


def test_closing_and_reopening_preserves_runtime_history(qapp):
    window = ChatWindow(DEFAULT_PROFILE)
    window.input_edit.setPlainText("你好")
    window.send_button.click()
    previous_history = window.history_view.toPlainText()

    window.show()
    window.close()
    window.show_and_activate()

    assert window.isVisible()
    assert window.history_view.toPlainText() == previous_history
    window.close()
