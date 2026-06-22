from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class LiveConversationSession(QObject):
    connected = Signal()
    audio_received = Signal(object)
    interrupted = Signal()
    error_occurred = Signal(str)
    closed = Signal()

    def connect(self) -> None:
        raise NotImplementedError

    def send_audio(self, chunk: bytes) -> None:
        raise NotImplementedError

    def interrupt(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


class AudioCapture(QObject):
    audio_chunk_available = Signal(object)
    error_occurred = Signal(str)

    def start(self) -> bool:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError


class AudioPlayback(QObject):
    error_occurred = Signal(str)

    def play_chunk(self, chunk: bytes) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError
