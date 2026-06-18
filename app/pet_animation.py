from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QSize, QTimer, Signal
from PySide6.QtGui import QPixmap


@dataclass(frozen=True)
class AnimationClip:
    frames: tuple[QPixmap, ...]
    durations_ms: tuple[int, ...]
    loop: bool
    return_to: str | None


class PetAnimationPlayer(QObject):
    """Validate and play manifest-defined desktop-pet animations."""

    frame_changed = Signal(QPixmap)
    animation_finished = Signal(str)

    REQUIRED_ANIMATIONS = frozenset({"idle", "blink", "wave"})
    REQUIRED_CANVAS = QSize(256, 320)

    def __init__(
        self,
        manifest_path: str | Path,
        blink_interval_provider: Callable[[], int] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.manifest_path = Path(manifest_path)
        self._blink_interval_provider = (
            blink_interval_provider
            if blink_interval_provider is not None
            else lambda: random.randint(3000, 6000)
        )
        self._clips: dict[str, AnimationClip] = {}
        self._default_animation = "idle"
        self.current_animation: str | None = None
        self.current_frame_index = 0

        self.frame_timer = QTimer(self)
        self.frame_timer.setSingleShot(True)
        self.frame_timer.timeout.connect(self.advance_frame)

        self.blink_timer = QTimer(self)
        self.blink_timer.setSingleShot(True)
        self.blink_timer.timeout.connect(self._trigger_blink)

    @property
    def is_available(self) -> bool:
        return bool(self._clips)

    def load(self) -> bool:
        self.stop()
        self._clips = {}
        self.current_animation = None
        self.current_frame_index = 0

        try:
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            clips, default_animation = self._validate_manifest(manifest)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return False

        self._clips = clips
        self._default_animation = default_animation
        return True

    def _validate_manifest(
        self,
        manifest: object,
    ) -> tuple[dict[str, AnimationClip], str]:
        if not isinstance(manifest, dict):
            raise ValueError("manifest root must be an object")
        if type(manifest.get("version")) is not int or manifest["version"] != 1:
            raise ValueError("manifest version must be 1")
        if manifest.get("canvas") != [256, 320]:
            raise ValueError("manifest canvas must be [256, 320]")

        animations = manifest.get("animations")
        if not isinstance(animations, dict):
            raise ValueError("animations must be an object")
        if not self.REQUIRED_ANIMATIONS.issubset(animations):
            raise ValueError("idle, blink, and wave are required")

        clips: dict[str, AnimationClip] = {}
        root = self.manifest_path.parent.resolve()
        for animation_name, raw_clip in animations.items():
            if not isinstance(animation_name, str) or not isinstance(raw_clip, dict):
                raise ValueError("animation definitions must be objects")

            frame_names = raw_clip.get("frames")
            durations = raw_clip.get("durations_ms")
            loop = raw_clip.get("loop")
            return_to = raw_clip.get("return_to")
            if not isinstance(frame_names, list) or not frame_names:
                raise ValueError("animation frames must be a non-empty list")
            if not all(isinstance(name, str) and name for name in frame_names):
                raise ValueError("frame paths must be strings")
            if not isinstance(durations, list) or len(durations) != len(frame_names):
                raise ValueError("frame and duration counts must match")
            if not all(type(duration) is int and duration > 0 for duration in durations):
                raise ValueError("durations must be positive integers")
            if not isinstance(loop, bool):
                raise ValueError("loop must be boolean")
            if return_to is not None and not isinstance(return_to, str):
                raise ValueError("return_to must be a string")

            frames = []
            for frame_name in frame_names:
                frame_path = (root / frame_name).resolve()
                if not frame_path.is_relative_to(root):
                    raise ValueError("frame path must stay inside the asset directory")
                pixmap = QPixmap(str(frame_path))
                if pixmap.isNull() or pixmap.size() != self.REQUIRED_CANVAS:
                    raise ValueError("frame is missing, damaged, or has the wrong size")
                frames.append(pixmap)

            clips[animation_name] = AnimationClip(
                frames=tuple(frames),
                durations_ms=tuple(durations),
                loop=loop,
                return_to=return_to,
            )

        default_animation = manifest.get("default_animation")
        if not isinstance(default_animation, str) or default_animation not in clips:
            raise ValueError("default animation is invalid")
        for clip in clips.values():
            if clip.return_to is not None and clip.return_to not in clips:
                raise ValueError("return_to animation is invalid")
        if not clips["idle"].loop:
            raise ValueError("idle must loop")
        for animation_name in ("blink", "wave"):
            clip = clips[animation_name]
            if clip.loop or clip.return_to != "idle":
                raise ValueError(f"{animation_name} must return to idle")
        return clips, default_animation

    def start(self) -> None:
        if self.is_available:
            self.play(self._default_animation)

    def play(self, animation_name: str) -> bool:
        clip = self._clips.get(animation_name)
        if clip is None:
            return False

        self.frame_timer.stop()
        self.blink_timer.stop()
        self.current_animation = animation_name
        self.current_frame_index = 0
        self._emit_current_frame()
        if animation_name == "idle":
            self._schedule_blink()
        return True

    def advance_frame(self) -> None:
        if self.current_animation is None:
            return
        clip = self._clips[self.current_animation]
        next_index = self.current_frame_index + 1
        if next_index < len(clip.frames):
            self.current_frame_index = next_index
            self._emit_current_frame()
            return
        if clip.loop:
            self.current_frame_index = 0
            self._emit_current_frame()
            return

        completed_animation = self.current_animation
        return_to = clip.return_to
        self.animation_finished.emit(completed_animation)
        if return_to is not None:
            self.play(return_to)
        else:
            self.frame_timer.stop()

    def _emit_current_frame(self) -> None:
        if self.current_animation is None:
            return
        clip = self._clips[self.current_animation]
        self.frame_changed.emit(clip.frames[self.current_frame_index])
        self.frame_timer.start(clip.durations_ms[self.current_frame_index])

    def _schedule_blink(self) -> None:
        interval = int(self._blink_interval_provider())
        self.blink_timer.start(max(1, interval))

    def _trigger_blink(self) -> None:
        if self.current_animation == "idle":
            self.play("blink")

    def stop(self) -> None:
        self.frame_timer.stop()
        self.blink_timer.stop()
