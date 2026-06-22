from __future__ import annotations

from app.voice.contracts import (
    AudioCapture,
    AudioPlayback,
    LiveConversationSession,
)


class FakeLiveSession(LiveConversationSession):
    def __init__(self) -> None:
        super().__init__()
        self.connect_calls = 0
        self.sent_audio: list[bytes] = []
        self.interrupt_calls = 0
        self.close_calls = 0
        self.is_closed = False

    def connect(self) -> None:
        self.connect_calls += 1

    def send_audio(self, chunk: bytes) -> None:
        self.sent_audio.append(bytes(chunk))

    def interrupt(self) -> None:
        self.interrupt_calls += 1
        self.interrupted.emit()

    def close(self) -> None:
        if self.is_closed:
            return
        self.close_calls += 1
        self.is_closed = True

    def emit_connected(self) -> None:
        self.connected.emit()

    def emit_audio(self, chunk: bytes) -> None:
        self.audio_received.emit(bytes(chunk))

    def fail(self, error_code: str) -> None:
        self.error_occurred.emit(error_code)

    def emit_closed(self) -> None:
        self.is_closed = True
        self.closed.emit()


class FakeAudioCapture(AudioCapture):
    def __init__(self) -> None:
        super().__init__()
        self.start_calls = 0
        self.stop_calls = 0
        self.is_started = False
        self.start_result = True

    def start(self) -> bool:
        self.start_calls += 1
        self.is_started = bool(self.start_result)
        return self.start_result

    def stop(self) -> None:
        if not self.is_started:
            return
        self.stop_calls += 1
        self.is_started = False

    def emit_audio(self, chunk: bytes) -> None:
        self.audio_chunk_available.emit(bytes(chunk))

    def fail(self, error_code: str) -> None:
        self.error_occurred.emit(error_code)


class FakeAudioPlayback(AudioPlayback):
    def __init__(self) -> None:
        super().__init__()
        self.played_chunks: list[bytes] = []
        self.stop_calls = 0
        self.close_calls = 0
        self.is_closed = False
        self._is_playing = False
        self._stop_requested = False

    def play_chunk(self, chunk: bytes) -> None:
        self.played_chunks.append(bytes(chunk))
        self._is_playing = True
        self._stop_requested = False

    def stop(self) -> None:
        if self._stop_requested:
            return
        self.stop_calls += 1
        self._is_playing = False
        self._stop_requested = True

    def close(self) -> None:
        if self.is_closed:
            return
        self.close_calls += 1
        self.is_closed = True
        self._is_playing = False
        self._stop_requested = True

    def fail(self, error_code: str) -> None:
        self.error_occurred.emit(error_code)
