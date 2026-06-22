from __future__ import annotations

import sys
import subprocess

from test_controller import RecordingClient, build_controller, wait_until

from app.voice import (
    FakeAudioCapture,
    FakeAudioPlayback,
    FakeLiveSession,
    LiveConversationController,
    LiveVoiceState,
)


def build_live_controller_parts():
    session = FakeLiveSession()
    capture = FakeAudioCapture()
    playback = FakeAudioPlayback()
    controller = LiveConversationController(
        session_factory=lambda: session,
        capture_factory=lambda: capture,
        playback_factory=lambda: playback,
    )
    return controller, session, capture, playback


def test_live_controller_defaults_to_disabled(qapp):
    controller, _, _, _ = build_live_controller_parts()

    assert controller.state is LiveVoiceState.DISABLED


def test_enable_moves_disabled_to_idle(qapp):
    controller, _, _, _ = build_live_controller_parts()
    states = []
    controller.state_changed.connect(states.append)

    controller.enable()

    assert controller.state is LiveVoiceState.IDLE
    assert states == [LiveVoiceState.IDLE]


def test_start_moves_idle_to_starting_to_listening(qapp):
    controller, session, capture, _ = build_live_controller_parts()
    states = []
    controller.state_changed.connect(states.append)

    controller.enable()
    controller.start()
    session.emit_connected()

    assert states == [
        LiveVoiceState.IDLE,
        LiveVoiceState.STARTING,
        LiveVoiceState.LISTENING,
    ]
    assert session.connect_calls == 1
    assert capture.start_calls == 1


def test_capture_chunks_send_only_while_listening(qapp):
    controller, session, capture, _ = build_live_controller_parts()

    capture.emit_audio(b"before")
    controller.enable()
    controller.start()
    capture.emit_audio(b"during_starting")
    session.emit_connected()
    capture.emit_audio(b"pcm")

    assert session.sent_audio == [b"pcm"]


def test_empty_capture_chunk_is_ignored(qapp):
    controller, session, capture, _ = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    capture.emit_audio(b"")

    assert session.sent_audio == []


def test_provider_audio_enters_playback_and_switches_to_speaking(qapp):
    controller, session, _, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    session.emit_audio(b"audio")

    assert controller.state is LiveVoiceState.SPEAKING
    assert playback.played_chunks == [b"audio"]


def test_interrupt_while_speaking_stops_playback_and_returns_to_listening(qapp):
    controller, session, _, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()
    session.emit_audio(b"audio")

    controller.interrupt()

    assert playback.stop_calls == 1
    assert session.interrupt_calls == 1
    assert controller.state is LiveVoiceState.LISTENING


def test_provider_error_releases_capture_session_and_playback(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    errors = []
    controller.error_occurred.connect(errors.append)
    controller.enable()
    controller.start()
    session.emit_connected()

    session.fail("provider_error")

    assert controller.state is LiveVoiceState.ERROR
    assert errors == ["provider_error"]
    assert capture.stop_calls == 1
    assert playback.stop_calls == 1
    assert session.close_calls == 1


def test_provider_close_releases_capture_session_and_playback(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    session.emit_closed()

    assert controller.state is LiveVoiceState.CLOSED
    assert capture.stop_calls == 1
    assert playback.stop_calls == 1
    assert session.close_calls == 0


def test_stop_is_idempotent(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    controller.stop()
    controller.stop()

    assert controller.state is LiveVoiceState.CLOSED
    assert capture.stop_calls == 1
    assert playback.stop_calls == 1
    assert session.close_calls == 1


def test_shutdown_is_idempotent_and_closes_playback(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()

    controller.shutdown()
    controller.shutdown()

    assert controller.state is LiveVoiceState.CLOSED
    assert capture.stop_calls == 1
    assert playback.stop_calls == 1
    assert playback.close_calls == 1
    assert session.close_calls == 1


def test_late_async_events_cannot_revive_closed_session(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()
    controller.stop()

    session.emit_audio(b"late audio")
    capture.emit_audio(b"late pcm")
    session.emit_connected()

    assert controller.state is LiveVoiceState.CLOSED
    assert playback.played_chunks == []
    assert session.sent_audio == []


def test_text_chat_submit_does_not_trigger_live_controller(qapp, tmp_path):
    live_controller, _, _, _ = build_live_controller_parts()
    controller, _ = build_controller(
        qapp,
        tmp_path,
        llm_client=RecordingClient(),
    )
    controller.live_conversation_controller = live_controller

    controller.submit_user_message("plain text", source="chat_window")
    wait_until(qapp, lambda: controller.chat_window.send_button.isEnabled())

    assert live_controller.state is LiveVoiceState.DISABLED


def test_live_start_and_stop_do_not_call_text_entry(
    qapp,
    tmp_path,
    monkeypatch,
):
    live_controller, session, _, _ = build_live_controller_parts()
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
    )

    live_controller.enable()
    live_controller.start()
    session.emit_connected()
    live_controller.stop()

    assert calls == []


def test_live_core_does_not_import_real_provider_or_audio_modules(qapp):
    controller, session, capture, playback = build_live_controller_parts()
    controller.enable()
    controller.start()
    session.emit_connected()
    capture.emit_audio(b"pcm")
    session.emit_audio(b"audio")
    controller.shutdown()

    assert "google.genai" not in sys.modules
    assert playback.played_chunks == [b"audio"]


def test_app_voice_import_does_not_load_qt_multimedia_or_provider_modules():
    script = (
        "import sys; "
        "import app.voice; "
        "print('PySide6.QtMultimedia' in sys.modules); "
        "print('google.genai' in sys.modules); "
        "print('PySide6.QtTextToSpeech' in sys.modules)"
    )

    result = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.splitlines() == ["False", "False", "False"]
