from __future__ import annotations

import app.voice.qt_playback as qt_playback
from app.voice.audio_format import GEMINI_OUTPUT_FORMAT
from app.voice.qt_playback import QtAudioPlayback


class FakeOutputDevice:
    def __init__(self, supported=True):
        self.supported = supported
        self.checked_formats = []

    def isFormatSupported(self, audio_format):
        self.checked_formats.append(audio_format)
        return self.supported


class FakePlaybackBuffer:
    def __init__(self, max_bytes: int):
        self.max_bytes = max_bytes
        self.chunks: list[bytes] = []
        self.clear_calls = 0
        self.close_calls = 0
        self.is_open = False

    @property
    def size_bytes(self):
        return sum(len(chunk) for chunk in self.chunks)

    def open(self):
        self.is_open = True

    def append(self, chunk: bytes):
        self.chunks.append(chunk)

    def clear(self):
        self.clear_calls += 1
        self.chunks.clear()

    def close(self):
        self.close_calls += 1
        self.is_open = False


class FakeAudioSink:
    def __init__(self):
        self.start_calls = 0
        self.stop_calls = 0
        self.started_with = None

    def start(self, buffer):
        self.start_calls += 1
        self.started_with = buffer

    def stop(self):
        self.stop_calls += 1


_UNSET = object()


class SinkFactory:
    def __init__(self, sink: FakeAudioSink):
        self.sink = sink
        self.calls = []

    def __call__(self, device, audio_format, parent):
        self.calls.append((device, audio_format, parent))
        return self.sink


def build_playback(*, device=_UNSET, sink=None, max_buffer_bytes=8):
    output_device = FakeOutputDevice() if device is _UNSET else device
    audio_sink = sink if sink is not None else FakeAudioSink()
    sink_factory = SinkFactory(audio_sink)
    buffers = []

    def buffer_factory(max_bytes):
        buffer = FakePlaybackBuffer(max_bytes)
        buffers.append(buffer)
        return buffer

    playback = QtAudioPlayback(
        device_provider=lambda: output_device,
        sink_factory=sink_factory,
        buffer_factory=buffer_factory,
        max_buffer_bytes=max_buffer_bytes,
    )
    return playback, output_device, audio_sink, sink_factory, buffers


def test_valid_pcm_enters_fake_sink_and_buffer(qapp):
    playback, device, sink, sink_factory, buffers = build_playback()

    playback.play_chunk(b"\x01\x00\x02\x00")

    assert len(sink_factory.calls) == 1
    assert sink_factory.calls[0][0] is device
    assert sink.start_calls == 1
    assert buffers[0].chunks == [b"\x01\x00\x02\x00"]


def test_empty_chunk_does_not_start_playback(qapp):
    playback, _, sink, _, buffers = build_playback()

    playback.play_chunk(b"")

    assert sink.start_calls == 0
    assert buffers == []


def test_misaligned_chunk_does_not_play(qapp):
    playback, _, sink, _, buffers = build_playback()

    playback.play_chunk(b"\x01")

    assert sink.start_calls == 0
    assert buffers == []


def test_stop_clears_buffer(qapp):
    playback, _, sink, _, buffers = build_playback()
    playback.play_chunk(b"\x01\x00\x02\x00")

    playback.stop()

    assert sink.stop_calls == 1
    assert buffers[0].chunks == []
    assert buffers[0].clear_calls == 1


def test_close_is_idempotent(qapp):
    playback, _, sink, _, buffers = build_playback()
    playback.play_chunk(b"\x01\x00")

    playback.close()
    playback.close()

    assert sink.stop_calls == 1
    assert buffers[0].close_calls == 1


def test_missing_output_device_emits_safe_error(qapp):
    playback, _, sink, _, _ = build_playback(device=None)
    errors = []
    playback.error_occurred.connect(errors.append)

    playback.play_chunk(b"\x01\x00")

    assert errors == ["audio_playback_device_unavailable"]
    assert sink.start_calls == 0


def test_unsupported_output_format_emits_safe_error(qapp):
    device = FakeOutputDevice(supported=False)
    playback, _, sink, _, _ = build_playback(device=device)
    errors = []
    playback.error_occurred.connect(errors.append)

    playback.play_chunk(b"\x01\x00")

    assert errors == ["audio_playback_format_unsupported"]
    assert sink.start_calls == 0


def test_buffer_has_upper_bound_and_overflow_drops_new_chunk(qapp):
    playback, _, _, _, buffers = build_playback(max_buffer_bytes=4)
    errors = []
    playback.error_occurred.connect(errors.append)

    playback.play_chunk(b"\x01\x00\x02\x00")
    playback.play_chunk(b"\x03\x00")

    assert buffers[0].chunks == [b"\x01\x00\x02\x00"]
    assert errors == ["audio_playback_buffer_overflow"]


def test_stop_and_close_ignore_late_writes(qapp):
    playback, _, sink, _, buffers = build_playback()
    playback.play_chunk(b"\x01\x00")

    playback.close()
    playback.play_chunk(b"\x02\x00")

    assert sink.start_calls == 1
    assert buffers[0].chunks == []


def test_playback_uses_injected_device_and_never_touches_real_speaker(qapp):
    playback, _, _, sink_factory, _ = build_playback()

    playback.play_chunk(b"\x01\x00")

    assert len(sink_factory.calls) == 1
    assert sink_factory.calls[0][1].sampleRate() == GEMINI_OUTPUT_FORMAT.sample_rate_hz


def test_playback_module_has_no_forbidden_runtime_dependencies():
    source = qt_playback.__file__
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
