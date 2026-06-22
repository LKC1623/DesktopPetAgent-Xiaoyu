from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ai.llm_client import LLMMessage, LLMResponse
from app.global_hotkey import DEFAULT_HOTKEY_ID, WM_HOTKEY
from test_controller import (
    RecordingClient,
    build_controller,
    build_fake_hotkey_manager,
    wait_until,
)


def test_main_chat_signal_uses_single_text_entry_once(
    qapp,
    tmp_path,
    monkeypatch,
):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(),
    )
    calls = []
    monkeypatch.setattr(
        controller,
        "_submit_text_message",
        lambda text, *, source: calls.append((text, source)),
        raising=False,
    )

    controller.chat_window.message_submitted.emit("main text")

    assert calls == [("main text", "chat_window")]


def test_quick_chat_signal_uses_single_text_entry_once(
    qapp,
    tmp_path,
    monkeypatch,
):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(),
    )
    calls = []
    monkeypatch.setattr(
        controller,
        "_submit_text_message",
        lambda text, *, source: calls.append((text, source)),
        raising=False,
    )

    controller.quick_chat_window.message_submitted.emit("quick text")

    assert calls == [("quick text", "quick_chat")]


def test_main_and_quick_chat_use_same_text_business_entry(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(),
    )

    assert hasattr(controller, "_submit_text_message")
    assert controller._submit_chat_message.__self__ is controller
    assert controller._submit_quick_chat_message.__self__ is controller


def test_source_records_origin_without_changing_message_type(qapp, tmp_path):
    client = RecordingClient()
    controller, _ = build_controller(qapp, tmp_path, llm_client=client)

    controller.submit_user_message("from main", source="chat_window")
    wait_until(qapp, lambda: len(client.calls) == 1)
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())
    controller.submit_user_message("from quick", source="quick_chat")
    wait_until(qapp, lambda: len(client.calls) == 2)

    assert client.calls[0][-1] == LLMMessage(
        role="user",
        content="from main",
    )
    assert client.calls[1][-1] == LLMMessage(
        role="user",
        content="from quick",
    )


def test_blank_text_is_not_sent_from_text_entry(qapp, tmp_path):
    client = RecordingClient()
    controller, _ = build_controller(qapp, tmp_path, llm_client=client)

    controller.submit_user_message("   \n", source="chat_window")
    qapp.processEvents()

    assert client.calls == []
    assert controller.chat_window.send_button.isEnabled()
    assert controller.quick_chat_window.send_button.isEnabled()


def test_normal_text_reply_restores_main_and_quick_input(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(LLMResponse("ok", "fake", "test-model")),
    )

    controller.submit_user_message("hello", source="chat_window")
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert controller.chat_window.input_edit.isEnabled()
    assert controller.chat_window.send_button.isEnabled()
    assert controller.quick_chat_window.input_edit.isEnabled()
    assert controller.quick_chat_window.send_button.isEnabled()


def test_provider_error_restores_main_and_quick_input(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(
            LLMResponse(
                text="",
                provider="fake",
                model="test-model",
                error="provider_error",
            )
        ),
    )

    controller.submit_user_message("hello", source="quick_chat")
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert controller.chat_window.input_edit.isEnabled()
    assert controller.chat_window.send_button.isEnabled()
    assert controller.quick_chat_window.input_edit.isEnabled()
    assert controller.quick_chat_window.send_button.isEnabled()


def test_ctrl_alt_space_only_controls_quick_text_chat(qapp, tmp_path):
    hotkey_manager, _, _ = build_fake_hotkey_manager(qapp)
    client = RecordingClient()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=client,
        global_hotkey_manager=hotkey_manager,
    )
    controller.start()

    hotkey_manager.native_event_filter.dispatch_message(
        WM_HOTKEY,
        DEFAULT_HOTKEY_ID,
    )
    qapp.processEvents()

    assert controller.quick_chat_window.isVisible()
    assert client.calls == []
    assert not hasattr(controller, "live_conversation_controller")
    controller.desktop_pet_window.hide()
    hotkey_manager.unregister()


def test_quick_chat_submit_remains_text_when_live_like_state_exists(
    qapp,
    tmp_path,
):
    client = RecordingClient()
    controller, _ = build_controller(qapp, tmp_path, llm_client=client)
    controller.live_state = "listening"
    controller.quick_chat_window.input_edit.setText("still text")

    QTest.keyClick(
        controller.quick_chat_window.input_edit,
        Qt.Key.Key_Return,
    )
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert client.calls[0][-1] == LLMMessage(
        role="user",
        content="still text",
    )


def test_text_chat_has_no_voice_tts_or_gemini_runtime(qapp, tmp_path):
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(),
    )

    controller.submit_user_message("hello", source="chat_window")

    assert not hasattr(controller, "live_conversation_controller")
    assert not hasattr(controller, "live_voice_controller")
    assert not hasattr(controller, "speech_output_controller")
    assert not hasattr(controller, "gemini_live_session")
