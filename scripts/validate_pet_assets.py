from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PySide6.QtGui import QImage, QImageReader


EXPECTED_CANVAS = [256, 320]
REQUIRED_ANIMATIONS = ("idle", "blink", "wave")
DEFAULT_ASSET_ROOT = (
    Path(__file__).resolve().parents[1] / "assets" / "character" / "pet"
)


def validate_assets(root: str | Path) -> list[str]:
    """Return every validation error found under a pet asset directory."""
    asset_root = Path(root)
    manifest_path = asset_root / "manifest.json"
    if not manifest_path.is_file():
        return [f"manifest.json is missing: {manifest_path}"]

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return [f"manifest.json is not valid JSON: {error}"]

    if not isinstance(manifest, dict):
        return ["manifest root must be a JSON object."]

    errors: list[str] = []
    if type(manifest.get("version")) is not int or manifest["version"] != 1:
        errors.append("manifest version must be 1.")
    if manifest.get("canvas") != EXPECTED_CANVAS:
        errors.append("manifest canvas must be [256, 320].")

    animations = manifest.get("animations")
    if not isinstance(animations, dict):
        errors.append("manifest animations must be a JSON object.")
        animations = {}

    for animation_name in REQUIRED_ANIMATIONS:
        if animation_name not in animations:
            errors.append(f"animation '{animation_name}' is missing.")

    for animation_name, animation in animations.items():
        if not isinstance(animation_name, str) or not isinstance(animation, dict):
            errors.append(f"animation '{animation_name}' must be a JSON object.")
            continue

        frames = animation.get("frames")
        durations = animation.get("durations_ms")
        if not isinstance(frames, list):
            errors.append(f"animation '{animation_name}' frames must be a list.")
            continue
        if not isinstance(durations, list):
            errors.append(
                f"animation '{animation_name}' durations_ms must be a list."
            )
        elif len(frames) != len(durations):
            errors.append(
                f"animation '{animation_name}' frame and duration counts must match."
            )

        for frame_name in frames:
            errors.extend(
                _validate_frame(asset_root, animation_name, frame_name)
            )

    return errors


def _validate_frame(
    asset_root: Path,
    animation_name: str,
    frame_name: Any,
) -> list[str]:
    if not isinstance(frame_name, str) or not frame_name:
        return [f"animation '{animation_name}' frame path must be a string."]

    errors: list[str] = []
    frame_path = asset_root / frame_name
    prefix = f"animation '{animation_name}' frame"

    if frame_path.suffix.lower() != ".png":
        errors.append(f"{prefix} must have a .png extension: {frame_name}")
    if not frame_path.is_file():
        errors.append(f"{prefix} is missing: {frame_name}")
        return errors

    encoded_format = bytes(QImageReader.imageFormat(str(frame_path))).lower()
    if encoded_format != b"png":
        errors.append(f"{prefix} is not encoded as PNG: {frame_name}")

    image = QImage(str(frame_path))
    if image.isNull():
        errors.append(f"{prefix} cannot be decoded: {frame_name}")
        return errors

    if image.width() != 256 or image.height() != 320:
        errors.append(
            f"{prefix} must be 256x320, got "
            f"{image.width()}x{image.height()}: {frame_name}"
        )
    if not image.hasAlphaChannel():
        errors.append(f"{prefix} has no alpha channel: {frame_name}")

    corners = (
        (0, 0),
        (image.width() - 1, 0),
        (0, image.height() - 1),
        (image.width() - 1, image.height() - 1),
    )
    if any(image.pixelColor(x, y).alpha() != 0 for x, y in corners):
        errors.append(f"{prefix} corners must be transparent: {frame_name}")
    return errors


def main(root: str | Path | None = None) -> int:
    errors = validate_assets(DEFAULT_ASSET_ROOT if root is None else root)
    if not errors:
        print("Pet assets validation passed.")
        return 0

    print("Pet assets validation failed:")
    for error in errors:
        print(f"- {error}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
