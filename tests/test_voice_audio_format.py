from __future__ import annotations

import pytest

from app.voice.audio_format import (
    GEMINI_INPUT_FORMAT,
    GEMINI_OUTPUT_FORMAT,
    PcmFormatSpec,
    normalize_pcm_chunk,
)


def test_gemini_input_format_is_16khz_mono_int16():
    assert GEMINI_INPUT_FORMAT.sample_rate_hz == 16_000
    assert GEMINI_INPUT_FORMAT.channel_count == 1
    assert GEMINI_INPUT_FORMAT.sample_width_bytes == 2
    assert GEMINI_INPUT_FORMAT.byte_order == "little"
    assert GEMINI_INPUT_FORMAT.signed is True


def test_gemini_output_format_is_24khz_mono_int16():
    assert GEMINI_OUTPUT_FORMAT.sample_rate_hz == 24_000
    assert GEMINI_OUTPUT_FORMAT.channel_count == 1
    assert GEMINI_OUTPUT_FORMAT.sample_width_bytes == 2
    assert GEMINI_OUTPUT_FORMAT.byte_order == "little"
    assert GEMINI_OUTPUT_FORMAT.signed is True


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"sample_rate_hz": 0}, "sample rate"),
        ({"channel_count": 2}, "mono"),
        ({"sample_width_bytes": 1}, "16-bit"),
    ],
)
def test_pcm_format_rejects_unsupported_shape(kwargs, message):
    values = {
        "sample_rate_hz": 16_000,
        "channel_count": 1,
        "sample_width_bytes": 2,
    }
    values.update(kwargs)

    with pytest.raises(ValueError, match=message):
        PcmFormatSpec(**values)


def test_empty_chunk_is_rejected():
    assert normalize_pcm_chunk(b"", GEMINI_INPUT_FORMAT) is None


def test_odd_byte_length_is_rejected():
    assert normalize_pcm_chunk(b"\x00", GEMINI_INPUT_FORMAT) is None


@pytest.mark.parametrize(
    "chunk",
    [
        b"\x00\x01\x02\x03",
        bytearray(b"\x00\x01\x02\x03"),
        memoryview(b"\x00\x01\x02\x03"),
    ],
)
def test_bytes_like_chunks_normalize_to_bytes(chunk):
    normalized = normalize_pcm_chunk(chunk, GEMINI_INPUT_FORMAT)

    assert normalized == b"\x00\x01\x02\x03"
    assert isinstance(normalized, bytes)


def test_duration_and_frame_calculation():
    assert GEMINI_INPUT_FORMAT.frame_size_bytes == 2
    assert GEMINI_INPUT_FORMAT.frame_count_for_bytes(32_000) == 16_000
    assert GEMINI_INPUT_FORMAT.duration_seconds_for_bytes(32_000) == 1.0
    assert GEMINI_OUTPUT_FORMAT.duration_seconds_for_bytes(48_000) == 1.0


def test_format_helpers_do_not_write_files(tmp_path):
    normalize_pcm_chunk(b"\x00\x00", GEMINI_INPUT_FORMAT)

    assert list(tmp_path.iterdir()) == []
