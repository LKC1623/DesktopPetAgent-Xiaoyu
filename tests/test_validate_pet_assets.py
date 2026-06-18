import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from scripts.validate_pet_assets import main, validate_assets


ANIMATION_NAMES = ("idle", "blink", "wave")


def save_frame(
    path: Path,
    *,
    width: int = 256,
    height: int = 320,
    alpha: bool = True,
    transparent_corners: bool = True,
    image_format: str = "PNG",
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixel_format = (
        QImage.Format.Format_ARGB32
        if alpha
        else QImage.Format.Format_RGB32
    )
    image = QImage(width, height, pixel_format)
    image.fill(Qt.GlobalColor.transparent if alpha else Qt.GlobalColor.white)
    image.setPixelColor(width // 2, height // 2, QColor(40, 180, 160, 255))
    if not transparent_corners:
        image.setPixelColor(0, 0, QColor(255, 0, 0, 255))
    assert image.save(str(path), image_format)


def create_valid_assets(root: Path) -> Path:
    animations = {}
    for name in ANIMATION_NAMES:
        frame_name = f"{name}/00.png"
        save_frame(root / frame_name)
        animations[name] = {
            "frames": [frame_name],
            "durations_ms": [100],
        }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "version": 1,
                "canvas": [256, 320],
                "animations": animations,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest_path


def read_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_manifest(path: Path, manifest: dict) -> None:
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def test_valid_assets_pass(qapp, tmp_path):
    create_valid_assets(tmp_path)

    assert validate_assets(tmp_path) == []


def test_missing_manifest_is_reported(qapp, tmp_path):
    errors = validate_assets(tmp_path)

    assert errors == [f"manifest.json is missing: {tmp_path / 'manifest.json'}"]


def test_invalid_json_is_reported(qapp, tmp_path):
    (tmp_path / "manifest.json").write_text("{bad json", encoding="utf-8")

    errors = validate_assets(tmp_path)

    assert len(errors) == 1
    assert errors[0].startswith("manifest.json is not valid JSON:")


def test_manifest_collects_version_canvas_required_and_count_errors(qapp, tmp_path):
    manifest_path = create_valid_assets(tmp_path)
    manifest = read_manifest(manifest_path)
    manifest["version"] = 2
    manifest["canvas"] = [320, 320]
    manifest["animations"].pop("wave")
    manifest["animations"]["idle"]["durations_ms"] = []
    write_manifest(manifest_path, manifest)

    errors = validate_assets(tmp_path)

    assert "manifest version must be 1." in errors
    assert "manifest canvas must be [256, 320]." in errors
    assert "animation 'wave' is missing." in errors
    assert "animation 'idle' frame and duration counts must match." in errors


def test_missing_frame_is_reported(qapp, tmp_path):
    create_valid_assets(tmp_path)
    (tmp_path / "wave" / "00.png").unlink()

    errors = validate_assets(tmp_path)

    assert "animation 'wave' frame is missing: wave/00.png" in errors


def test_non_png_extension_and_content_are_reported(qapp, tmp_path):
    manifest_path = create_valid_assets(tmp_path)
    manifest = read_manifest(manifest_path)
    manifest["animations"]["wave"]["frames"] = ["wave/00.jpg"]
    save_frame(tmp_path / "wave" / "00.jpg", image_format="JPEG")
    disguised_png = tmp_path / "blink" / "00.png"
    save_frame(disguised_png, alpha=False, image_format="JPEG")
    write_manifest(manifest_path, manifest)

    errors = validate_assets(tmp_path)

    assert "animation 'wave' frame must have a .png extension: wave/00.jpg" in errors
    assert "animation 'wave' frame is not encoded as PNG: wave/00.jpg" in errors
    assert "animation 'blink' frame is not encoded as PNG: blink/00.png" in errors


def test_undecodable_frame_is_reported(qapp, tmp_path):
    create_valid_assets(tmp_path)
    (tmp_path / "blink" / "00.png").write_text("damaged", encoding="utf-8")

    errors = validate_assets(tmp_path)

    assert "animation 'blink' frame cannot be decoded: blink/00.png" in errors


def test_wrong_size_no_alpha_and_opaque_corner_are_all_reported(qapp, tmp_path):
    create_valid_assets(tmp_path)
    save_frame(tmp_path / "idle" / "00.png", width=128, height=160)
    save_frame(tmp_path / "blink" / "00.png", alpha=False)
    save_frame(
        tmp_path / "wave" / "00.png",
        transparent_corners=False,
    )

    errors = validate_assets(tmp_path)

    assert "animation 'idle' frame must be 256x320, got 128x160: idle/00.png" in errors
    assert "animation 'blink' frame has no alpha channel: blink/00.png" in errors
    assert "animation 'wave' frame corners must be transparent: wave/00.png" in errors


def test_main_prints_success_and_returns_zero(qapp, tmp_path, capsys):
    create_valid_assets(tmp_path)

    exit_code = main(tmp_path)

    assert exit_code == 0
    assert capsys.readouterr().out.strip() == "Pet assets validation passed."


def test_main_prints_all_errors_and_returns_one(qapp, tmp_path, capsys):
    manifest_path = create_valid_assets(tmp_path)
    manifest = read_manifest(manifest_path)
    manifest["version"] = 2
    manifest["canvas"] = [1, 1]
    write_manifest(manifest_path, manifest)

    exit_code = main(tmp_path)
    output = capsys.readouterr().out

    assert exit_code == 1
    assert "manifest version must be 1." in output
    assert "manifest canvas must be [256, 320]." in output
