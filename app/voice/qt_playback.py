from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QIODevice

from app.voice.audio_format import (
    GEMINI_OUTPUT_FORMAT,
    PcmFormatSpec,
    normalize_pcm_chunk,
    to_q_audio_format,
)
from app.voice.contracts import AudioPlayback


DEFAULT_PLAYBACK_BUFFER_BYTES = 24_000 * 2 * 3


def _default_audio_output_device():
    from PySide6.QtMultimedia import QMediaDevices

    return QMediaDevices.defaultAudioOutput()


def _default_sink_factory(device, audio_format, parent):
    from PySide6.QtMultimedia import QAudioSink

    return QAudioSink(device, audio_format, parent)


def _default_format_support_checker(device, audio_format) -> bool:
    checker = getattr(device, "isFormatSupported", None)
    return bool(checker and checker(audio_format))


def _device_is_unavailable(device) -> bool:
    if device is None:
        return True
    is_null = getattr(device, "isNull", None)
    return bool(is_null and is_null())


class PcmPlaybackBuffer(QIODevice):
    def __init__(self, max_bytes: int) -> None:
        super().__init__()
        self.max_bytes = max_bytes
        self._buffer = bytearray()

    @property
    def size_bytes(self) -> int:
        return len(self._buffer)

    def open(self) -> None:  # type: ignore[override]
        super().open(QIODevice.OpenModeFlag.ReadOnly)

    def append(self, chunk: bytes) -> None:
        self._buffer.extend(chunk)
        self.readyRead.emit()

    def clear(self) -> None:
        self._buffer.clear()

    def close(self) -> None:  # type: ignore[override]
        self.clear()
        super().close()

    def bytesAvailable(self) -> int:  # type: ignore[override]
        return len(self._buffer) + super().bytesAvailable()

    def readData(self, maxlen: int) -> bytes:  # type: ignore[override]
        if maxlen <= 0 or not self._buffer:
            return b""
        size = min(maxlen, len(self._buffer))
        data = bytes(self._buffer[:size])
        del self._buffer[:size]
        return data

    def writeData(self, data: bytes) -> int:  # type: ignore[override]
        return -1


class QtAudioPlayback(AudioPlayback):
    def __init__(
        self,
        *,
        pcm_format: PcmFormatSpec = GEMINI_OUTPUT_FORMAT,
        device_provider: Callable[[], object] = _default_audio_output_device,
        sink_factory: Callable[
            [object, object, object],
            object,
        ] = _default_sink_factory,
        buffer_factory: Callable[[int], object] = PcmPlaybackBuffer,
        format_support_checker: Callable[
            [object, object],
            bool,
        ] = _default_format_support_checker,
        max_buffer_bytes: int = DEFAULT_PLAYBACK_BUFFER_BYTES,
    ) -> None:
        super().__init__()
        self.pcm_format = pcm_format
        self.max_buffer_bytes = max(0, int(max_buffer_bytes))
        self._device_provider = device_provider
        self._sink_factory = sink_factory
        self._buffer_factory = buffer_factory
        self._format_support_checker = format_support_checker
        self._audio_sink = None
        self._buffer = None
        self._is_closed = False

    @property
    def buffered_bytes(self) -> int:
        if self._buffer is None:
            return 0
        return int(getattr(self._buffer, "size_bytes", 0))

    def play_chunk(self, chunk: bytes | bytearray | memoryview) -> None:
        if self._is_closed:
            return
        normalized = normalize_pcm_chunk(chunk, self.pcm_format)
        if normalized is None:
            return
        if not self._ensure_started():
            return
        if self.buffered_bytes + len(normalized) > self.max_buffer_bytes:
            self.error_occurred.emit("audio_playback_buffer_overflow")
            return
        try:
            self._buffer.append(normalized)
        except Exception:
            self.error_occurred.emit("audio_playback_write_failed")
            self.stop()

    def stop(self) -> None:
        sink = self._audio_sink
        buffer = self._buffer
        self._audio_sink = None
        self._buffer = None
        if sink is not None:
            try:
                sink.stop()
            except Exception:
                self.error_occurred.emit("audio_playback_stop_failed")
        if buffer is not None:
            try:
                buffer.clear()
            except Exception:
                self.error_occurred.emit("audio_playback_buffer_clear_failed")

    def close(self) -> None:
        if self._is_closed:
            return
        sink = self._audio_sink
        buffer = self._buffer
        self._audio_sink = None
        self._buffer = None
        self._is_closed = True
        if sink is not None:
            try:
                sink.stop()
            except Exception:
                self.error_occurred.emit("audio_playback_stop_failed")
        if buffer is not None:
            try:
                buffer.clear()
                buffer.close()
            except Exception:
                self.error_occurred.emit("audio_playback_close_failed")

    def _ensure_started(self) -> bool:
        if self._audio_sink is not None and self._buffer is not None:
            return True

        device = self._device_provider()
        if _device_is_unavailable(device):
            self.error_occurred.emit("audio_playback_device_unavailable")
            return False

        audio_format = to_q_audio_format(self.pcm_format)
        if not self._format_support_checker(device, audio_format):
            self.error_occurred.emit("audio_playback_format_unsupported")
            return False

        try:
            audio_sink = self._sink_factory(device, audio_format, self)
            buffer = self._buffer_factory(self.max_buffer_bytes)
            buffer.open()
            audio_sink.start(buffer)
        except Exception:
            self.error_occurred.emit("audio_playback_start_failed")
            return False

        self._audio_sink = audio_sink
        self._buffer = buffer
        return True
