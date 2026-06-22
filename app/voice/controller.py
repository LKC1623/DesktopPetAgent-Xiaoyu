from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from app.voice.contracts import (
    AudioCapture,
    AudioPlayback,
    LiveConversationSession,
)
from app.voice.state import LiveVoiceState


class LiveConversationController(QObject):
    state_changed = Signal(object)
    error_occurred = Signal(str)

    def __init__(
        self,
        *,
        session_factory: Callable[[], LiveConversationSession],
        capture_factory: Callable[[], AudioCapture],
        playback_factory: Callable[[], AudioPlayback],
    ) -> None:
        super().__init__()
        self._session_factory = session_factory
        self._capture_factory = capture_factory
        self._playback_factory = playback_factory
        self._state = LiveVoiceState.DISABLED
        self._session: LiveConversationSession | None = None
        self._capture: AudioCapture | None = None
        self._playback: AudioPlayback | None = None

    @property
    def state(self) -> LiveVoiceState:
        return self._state

    def enable(self) -> None:
        if self._state is LiveVoiceState.IDLE:
            return
        self._set_state(LiveVoiceState.IDLE)

    def disable(self) -> None:
        self._release_resources(close_session=True, close_playback=True)
        self._set_state(LiveVoiceState.DISABLED)

    def start(self) -> None:
        if self._state not in {
            LiveVoiceState.IDLE,
            LiveVoiceState.ERROR,
            LiveVoiceState.CLOSED,
        }:
            return
        self._release_resources(close_session=True, close_playback=True)
        try:
            session = self._session_factory()
            capture = self._capture_factory()
            playback = self._playback_factory()
        except Exception:
            self._handle_error("live_voice_dependency_error")
            return

        self._session = session
        self._capture = capture
        self._playback = playback
        self._wire_session(session)
        self._wire_capture(capture)
        self._wire_playback(playback)

        self._set_state(LiveVoiceState.STARTING)
        try:
            session.connect()
        except Exception:
            self._handle_error("live_voice_connect_error")

    def stop(self) -> None:
        if self._session is None and self._capture is None and self._playback is None:
            if self._state is not LiveVoiceState.DISABLED:
                self._set_state(LiveVoiceState.CLOSED)
            return
        self._set_state(LiveVoiceState.STOPPING)
        self._release_resources(close_session=True, close_playback=False)
        self._set_state(LiveVoiceState.CLOSED)

    def shutdown(self) -> None:
        if self._session is None and self._capture is None and self._playback is None:
            if self._state is not LiveVoiceState.DISABLED:
                self._set_state(LiveVoiceState.CLOSED)
            return
        self._set_state(LiveVoiceState.STOPPING)
        self._release_resources(close_session=True, close_playback=True)
        self._set_state(LiveVoiceState.CLOSED)

    def interrupt(self) -> None:
        if self._state is not LiveVoiceState.SPEAKING:
            return
        if self._playback is not None:
            self._safe_call(self._playback.stop, "live_voice_playback_error")
        if self._session is not None:
            self._safe_call(self._session.interrupt, "live_voice_interrupt_error")
        if self._session is not None:
            self._set_state(LiveVoiceState.LISTENING)

    def _wire_session(self, session: LiveConversationSession) -> None:
        session.connected.connect(
            lambda session=session: self._on_session_connected(session)
        )
        session.audio_received.connect(
            lambda chunk, session=session: self._on_session_audio(session, chunk)
        )
        session.interrupted.connect(
            lambda session=session: self._on_session_interrupted(session)
        )
        session.error_occurred.connect(
            lambda error, session=session: self._on_session_error(
                session,
                error,
            )
        )
        session.closed.connect(
            lambda session=session: self._on_session_closed(session)
        )

    def _wire_capture(self, capture: AudioCapture) -> None:
        capture.audio_chunk_available.connect(
            lambda chunk, capture=capture: self._on_capture_audio(capture, chunk)
        )
        capture.error_occurred.connect(
            lambda error, capture=capture: self._on_capture_error(
                capture,
                error,
            )
        )

    def _wire_playback(self, playback: AudioPlayback) -> None:
        playback.error_occurred.connect(self._handle_error)

    def _on_session_connected(self, session: LiveConversationSession) -> None:
        if session is not self._session or self._state is not LiveVoiceState.STARTING:
            return
        if self._capture is None:
            self._handle_error("live_voice_capture_missing")
            return
        try:
            capture_started = self._capture.start()
        except Exception:
            self._handle_error("live_voice_capture_error")
            return
        if not capture_started:
            self._handle_error("live_voice_capture_unavailable")
            return
        self._set_state(LiveVoiceState.LISTENING)

    def _on_capture_audio(self, capture: AudioCapture, chunk: object) -> None:
        if capture is not self._capture:
            return
        if self._state is not LiveVoiceState.LISTENING:
            return
        if not isinstance(chunk, (bytes, bytearray)) or not chunk:
            return
        if self._session is None:
            return
        try:
            self._session.send_audio(bytes(chunk))
        except Exception:
            self._handle_error("live_voice_send_audio_error")

    def _on_capture_error(self, capture: AudioCapture, error_code: str) -> None:
        if capture is not self._capture:
            return
        self._handle_error(error_code)

    def _on_session_audio(
        self,
        session: LiveConversationSession,
        chunk: object,
    ) -> None:
        if session is not self._session:
            return
        if self._state in {
            LiveVoiceState.DISABLED,
            LiveVoiceState.STOPPING,
            LiveVoiceState.CLOSED,
            LiveVoiceState.ERROR,
        }:
            return
        if not isinstance(chunk, (bytes, bytearray)) or not chunk:
            return
        if self._playback is None:
            self._handle_error("live_voice_playback_missing")
            return
        try:
            self._playback.play_chunk(bytes(chunk))
        except Exception:
            self._handle_error("live_voice_playback_error")
            return
        self._set_state(LiveVoiceState.SPEAKING)

    def _on_session_interrupted(self, session: LiveConversationSession) -> None:
        if session is not self._session:
            return
        if self._playback is not None:
            self._safe_call(self._playback.stop, "live_voice_playback_error")
        if self._state not in {
            LiveVoiceState.DISABLED,
            LiveVoiceState.ERROR,
            LiveVoiceState.CLOSED,
            LiveVoiceState.STOPPING,
        }:
            self._set_state(LiveVoiceState.LISTENING)

    def _on_session_error(
        self,
        session: LiveConversationSession,
        error_code: str,
    ) -> None:
        if session is not self._session:
            return
        self._handle_error(error_code)

    def _on_session_closed(self, session: LiveConversationSession) -> None:
        if session is not self._session:
            return
        self._release_resources(close_session=False, close_playback=False)
        self._set_state(LiveVoiceState.CLOSED)

    def _handle_error(self, error_code: str) -> None:
        safe_error = error_code or "live_voice_error"
        self._release_resources(close_session=True, close_playback=False)
        self._set_state(LiveVoiceState.ERROR)
        self.error_occurred.emit(safe_error)

    def _release_resources(
        self,
        *,
        close_session: bool,
        close_playback: bool,
    ) -> None:
        capture = self._capture
        session = self._session
        playback = self._playback
        self._capture = None
        self._session = None
        self._playback = None

        if capture is not None:
            self._safe_call(capture.stop, "live_voice_capture_error")
        if playback is not None:
            self._safe_call(playback.stop, "live_voice_playback_error")
        if close_session and session is not None:
            self._safe_call(session.close, "live_voice_close_error")
        if close_playback and playback is not None:
            self._safe_call(playback.close, "live_voice_playback_error")

    def _safe_call(self, callback: Callable[[], object], error_code: str) -> None:
        try:
            callback()
        except Exception:
            self.error_occurred.emit(error_code)

    def _set_state(self, state: LiveVoiceState) -> None:
        if state is self._state:
            return
        self._state = state
        self.state_changed.emit(state)
