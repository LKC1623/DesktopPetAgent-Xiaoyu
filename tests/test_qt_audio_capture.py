from __future__ import annotations

from PySide6.QtCore import QObject, Signal

import app.voice.qt_capture as qt_capture
from app.voice.audio_format import GEMINI_INPUT_FORMAT
from app.voice.qt_capture import QtAudioCapture


class FakeInputDevice:
    def __init__(self, supported=True):
        self.supported = supported
        self.checked_formats = []

    def isFormatSupported(self, audio_format):
        self.checked_formats.append(audio_format)
        return self.supported


class FakeInputIoDevice(QObject):
    readyRead = Signal()

    def __init__(self):
        super().__init__()
        self._chunks: list[bytes] = []
        self.read_calls = 0

    def queue(self, chunk: bytes) -> None:
        self._chunks.append(chunk)

    def readAll(self):
        self.read_calls += 1
        if not self._chunks:
            return b""
        return self._chunks.pop(0)

    def emit_ready(self) -> None:
        self.readyRead.emit()


class FakeAudioSource:
    def __init__(self, io_device: FakeInputIoDevice | None):
        self.io_device = io_device
        self.start_calls = 0
        self.stop_calls = 0

    def start(self):
        self.start_calls += 1
        return self.io_device

    def stop(self):
        self.stop_calls += 1


_UNSET = object()


class SourceFactory:
    def __init__(self, source: FakeAudioSource):
        self.source = source
        self.calls = []

    def __call__(self, device, audio_format, parent):
        self.calls.append((device, audio_format, parent))
        return self.source


def build_capture(*, device=_UNSET, source=None):
    io_device = FakeInputIoDevice()
    input_device = FakeInputDevice() if device is _UNSET else device
    audio_source = source if source is not None else FakeAudioSource(io_device)
    source_factory = SourceFactory(audio_source)
    capture = QtAudioCapture(
        device_provider=lambda: input_device,
        source_factory=source_factory,
    )
    return capture, input_device, io_device, audio_source, source_factory


def test_start_success_creates_one_source(qapp):
    capture, device, _, source, source_factory = build_capture()

    assert capture.start() is True

    assert source.start_calls == 1
    assert len(source_factory.calls) == 1
    assert source_factory.calls[0][0] is device


def test_repeated_start_does_not_reopen_device(qapp):
    capture, _, _, source, source_factory = build_capture()

    assert capture.start() is True
    assert capture.start() is True

    assert source.start_calls == 1
    assert len(source_factory.calls) == 1


def test_ready_read_emits_non_empty_aligned_pcm(qapp):
    capture, _, io_device, _, _ = build_capture()
    chunks = []
    capture.audio_chunk_available.connect(chunks.append)
    capture.start()
    io_device.queue(b"\x01\x00\x02\x00")

    io_device.emit_ready()

    assert chunks == [b"\x01\x00\x02\x00"]


def test_ready_read_ignores_empty_and_misaligned_chunks(qapp):
    capture, _, io_device, _, _ = build_capture()
    chunks = []
    capture.audio_chunk_available.connect(chunks.append)
    capture.start()

    io_device.queue(b"")
    io_device.emit_ready()
    io_device.queue(b"\x01")
    io_device.emit_ready()

    assert chunks == []


def test_stop_prevents_late_ready_read_chunks(qapp):
    capture, _, io_device, source, _ = build_capture()
    chunks = []
    capture.audio_chunk_available.connect(chunks.append)
    capture.start()

    capture.stop()
    io_device.queue(b"\x01\x00")
    io_device.emit_ready()

    assert chunks == []
    assert source.stop_calls == 1


def test_missing_device_emits_safe_error(qapp):
    capture, _, _, _, _ = build_capture(device=None)
    errors = []
    capture.error_occurred.connect(errors.append)

    assert capture.start() is False

    assert errors == ["audio_capture_device_unavailable"]


def test_unsupported_format_emits_safe_error(qapp):
    device = FakeInputDevice(supported=False)
    capture, _, _, source, _ = build_capture(device=device)
    errors = []
    capture.error_occurred.connect(errors.append)

    assert capture.start() is False

    assert errors == ["audio_capture_format_unsupported"]
    assert source.start_calls == 0


def test_stop_and_close_are_idempotent(qapp):
    capture, _, _, source, _ = build_capture()
    capture.start()

    capture.stop()
    capture.stop()
    capture.close()
    capture.close()

    assert source.stop_calls == 1


def test_close_prevents_late_events_from_reviving_capture(qapp):
    capture, _, io_device, _, _ = build_capture()
    chunks = []
    capture.audio_chunk_available.connect(chunks.append)
    capture.start()

    capture.close()
    io_device.queue(b"\x01\x00")
    io_device.emit_ready()

    assert chunks == []


def test_capture_uses_injected_device_and_never_touches_real_microphone(qapp):
    capture, _, _, _, source_factory = build_capture()

    capture.start()

    assert len(source_factory.calls) == 1
    assert source_factory.calls[0][1].sampleRate() == GEMINI_INPUT_FORMAT.sample_rate_hz


def test_capture_module_has_no_forbidden_runtime_dependencies():
    source = qt_capture.__file__
    text = open(source, encoding="utf-8").read()

    for forbidden in (
        "google.genai",
        "DeepSeek",
        "ChatWindow",
        "QuickChat",
        "QtTextToSpeech",
        "mouse",
    ):
        assert forbidden not in text
