from __future__ import annotations

from collections.abc import Callable

from app.voice.audio_format import (
    GEMINI_INPUT_FORMAT,
    PcmFormatSpec,
    normalize_pcm_chunk,
    to_q_audio_format,
)
from app.voice.contracts import AudioCapture


def _default_audio_input_device():
    from PySide6.QtMultimedia import QMediaDevices

    return QMediaDevices.defaultAudioInput()


def _default_source_factory(device, audio_format, parent):
    from PySide6.QtMultimedia import QAudioSource

    return QAudioSource(device, audio_format, parent)


def _default_format_support_checker(device, audio_format) -> bool:
    checker = getattr(device, "isFormatSupported", None)
    return bool(checker and checker(audio_format))


def _device_is_unavailable(device) -> bool:
    if device is None:
        return True
    is_null = getattr(device, "isNull", None)
    return bool(is_null and is_null())


class QtAudioCapture(AudioCapture):
    def __init__(
        self,
        *,
        pcm_format: PcmFormatSpec = GEMINI_INPUT_FORMAT,
        device_provider: Callable[[], object] = _default_audio_input_device,
        source_factory: Callable[
            [object, object, object],
            object,
        ] = _default_source_factory,
        format_support_checker: Callable[
            [object, object],
            bool,
        ] = _default_format_support_checker,
    ) -> None:
        super().__init__()
        self.pcm_format = pcm_format
        self._device_provider = device_provider
        self._source_factory = source_factory
        self._format_support_checker = format_support_checker
        self._audio_source = None
        self._io_device = None
        self._is_running = False
        self._is_closed = False

    @property
    def is_running(self) -> bool:
        return self._is_running

    def start(self) -> bool:
        if self._is_closed:
            self.error_occurred.emit("audio_capture_closed")
            return False
        if self._is_running:
            return True

        device = self._device_provider()
        if _device_is_unavailable(device):
            self.error_occurred.emit("audio_capture_device_unavailable")
            return False

        audio_format = to_q_audio_format(self.pcm_format)
        if not self._format_support_checker(device, audio_format):
            self.error_occurred.emit("audio_capture_format_unsupported")
            return False

        try:
            audio_source = self._source_factory(device, audio_format, self)
            io_device = audio_source.start()
        except Exception:
            self.error_occurred.emit("audio_capture_start_failed")
            return False

        if io_device is None:
            self._safe_stop_source(audio_source)
            self.error_occurred.emit("audio_capture_start_failed")
            return False

        ready_read = getattr(io_device, "readyRead", None)
        if ready_read is None:
            self._safe_stop_source(audio_source)
            self.error_occurred.emit("audio_capture_start_failed")
            return False

        self._audio_source = audio_source
        self._io_device = io_device
        self._is_running = True
        ready_read.connect(self._read_available)
        return True

    def stop(self) -> None:
        if not self._is_running and self._audio_source is None:
            return

        io_device = self._io_device
        ready_read = getattr(io_device, "readyRead", None)
        if ready_read is not None:
            try:
                ready_read.disconnect(self._read_available)
            except (RuntimeError, TypeError):
                pass

        audio_source = self._audio_source
        self._is_running = False
        self._io_device = None
        self._audio_source = None
        if audio_source is not None:
            self._safe_stop_source(audio_source)

    def close(self) -> None:
        if self._is_closed:
            return
        self.stop()
        self._is_closed = True

    def _read_available(self) -> None:
        if not self._is_running or self._io_device is None:
            return
        try:
            raw_chunk = self._io_device.readAll()
        except Exception:
            self.error_occurred.emit("audio_capture_read_failed")
            self.stop()
            return
        chunk = normalize_pcm_chunk(raw_chunk, self.pcm_format)
        if chunk is None:
            return
        self.audio_chunk_available.emit(chunk)

    def _safe_stop_source(self, audio_source) -> None:
        try:
            audio_source.stop()
        except Exception:
            self.error_occurred.emit("audio_capture_stop_failed")
