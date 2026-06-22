from __future__ import annotations

from dataclasses import dataclass
from typing import SupportsBytes


@dataclass(frozen=True)
class PcmFormatSpec:
    sample_rate_hz: int
    channel_count: int
    sample_width_bytes: int
    byte_order: str = "little"
    signed: bool = True

    def __post_init__(self) -> None:
        if self.sample_rate_hz <= 0:
            raise ValueError("sample rate must be positive")
        if self.channel_count != 1:
            raise ValueError("PCM format must be mono")
        if self.sample_width_bytes != 2 or not self.signed:
            raise ValueError("PCM format must be signed 16-bit")
        if self.byte_order != "little":
            raise ValueError("PCM format must be little-endian")

    @property
    def frame_size_bytes(self) -> int:
        return self.channel_count * self.sample_width_bytes

    def is_aligned(self, byte_count: int) -> bool:
        return byte_count > 0 and byte_count % self.frame_size_bytes == 0

    def frame_count_for_bytes(self, byte_count: int) -> int:
        if byte_count < 0:
            raise ValueError("byte count must not be negative")
        return byte_count // self.frame_size_bytes

    def duration_seconds_for_bytes(self, byte_count: int) -> float:
        frames = self.frame_count_for_bytes(byte_count)
        return frames / self.sample_rate_hz


GEMINI_INPUT_FORMAT = PcmFormatSpec(
    sample_rate_hz=16_000,
    channel_count=1,
    sample_width_bytes=2,
)

GEMINI_OUTPUT_FORMAT = PcmFormatSpec(
    sample_rate_hz=24_000,
    channel_count=1,
    sample_width_bytes=2,
)


def normalize_pcm_chunk(
    chunk: bytes | bytearray | memoryview | SupportsBytes,
    pcm_format: PcmFormatSpec,
) -> bytes | None:
    try:
        normalized = bytes(chunk)
    except (TypeError, ValueError):
        return None
    if not pcm_format.is_aligned(len(normalized)):
        return None
    return normalized


def to_q_audio_format(pcm_format: PcmFormatSpec):
    from PySide6.QtMultimedia import QAudioFormat

    audio_format = QAudioFormat()
    audio_format.setSampleRate(pcm_format.sample_rate_hz)
    audio_format.setChannelCount(pcm_format.channel_count)
    audio_format.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    return audio_format
