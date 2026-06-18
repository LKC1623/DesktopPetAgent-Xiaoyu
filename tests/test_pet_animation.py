import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from app.pet_animation import PetAnimationPlayer


ANIMATION_NAMES = ("idle", "blink", "wave")


def save_frame(path: Path, color: Qt.GlobalColor = Qt.GlobalColor.red) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = QImage(256, 320, QImage.Format.Format_ARGB32)
    image.fill(color)
    assert image.save(str(path))


def create_animation_tree(root: Path) -> Path:
    animations = {}
    colors = (
        Qt.GlobalColor.red,
        Qt.GlobalColor.green,
        Qt.GlobalColor.blue,
    )
    for animation_name, color in zip(ANIMATION_NAMES, colors):
        frame_names = [f"{animation_name}/00.png", f"{animation_name}/01.png"]
        for frame_name in frame_names:
            save_frame(root / frame_name, color)
        animations[animation_name] = {
            "frames": frame_names,
            "durations_ms": [600, 600],
            "loop": animation_name == "idle",
        }
        if animation_name != "idle":
            animations[animation_name]["return_to"] = "idle"

    manifest = {
        "version": 1,
        "canvas": [256, 320],
        "default_animation": "idle",
        "animations": animations,
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return manifest_path


def read_manifest(manifest_path: Path) -> dict:
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def write_manifest(manifest_path: Path, manifest: dict) -> None:
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def test_valid_manifest_loads_and_start_emits_idle_frame(qapp, tmp_path):
    manifest_path = create_animation_tree(tmp_path)
    player = PetAnimationPlayer(manifest_path, lambda: 999_999)
    emitted = []
    player.frame_changed.connect(emitted.append)

    assert player.load()
    player.start()

    assert player.is_available
    assert player.current_animation == "idle"
    assert player.current_frame_index == 0
    assert emitted[-1].size().width() == 256
    assert emitted[-1].size().height() == 320
    player.stop()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda manifest: manifest.update(version=2),
        lambda manifest: manifest.update(canvas=[320, 320]),
        lambda manifest: manifest["animations"].pop("wave"),
        lambda manifest: manifest["animations"]["idle"].update(
            durations_ms=[600]
        ),
    ],
)
def test_invalid_manifest_structure_is_rejected(qapp, tmp_path, mutate):
    manifest_path = create_animation_tree(tmp_path)
    manifest = read_manifest(manifest_path)
    mutate(manifest)
    write_manifest(manifest_path, manifest)

    player = PetAnimationPlayer(manifest_path)

    assert not player.load()
    assert not player.is_available


@pytest.mark.parametrize("failure", ["missing", "damaged", "wrong_size"])
def test_invalid_frame_makes_entire_manifest_unavailable(qapp, tmp_path, failure):
    manifest_path = create_animation_tree(tmp_path)
    frame_path = tmp_path / "wave" / "01.png"
    if failure == "missing":
        frame_path.unlink()
    elif failure == "damaged":
        frame_path.write_text("not an image", encoding="utf-8")
    else:
        image = QImage(128, 160, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.yellow)
        assert image.save(str(frame_path))

    player = PetAnimationPlayer(manifest_path)

    assert not player.load()
    assert not player.is_available


def test_idle_loops_with_manual_frame_advancement(qapp, tmp_path):
    player = PetAnimationPlayer(create_animation_tree(tmp_path), lambda: 999_999)
    assert player.load()
    player.start()

    player.advance_frame()
    assert player.current_frame_index == 1
    player.advance_frame()

    assert player.current_animation == "idle"
    assert player.current_frame_index == 0
    player.stop()


@pytest.mark.parametrize("animation_name", ["blink", "wave"])
def test_non_looping_animation_returns_to_idle(qapp, tmp_path, animation_name):
    player = PetAnimationPlayer(create_animation_tree(tmp_path), lambda: 999_999)
    completed = []
    player.animation_finished.connect(completed.append)
    assert player.load()
    player.start()

    assert player.play(animation_name)
    player.advance_frame()
    assert player.current_frame_index == 1
    player.advance_frame()

    assert completed == [animation_name]
    assert player.current_animation == "idle"
    assert player.current_frame_index == 0
    player.stop()


def test_blink_interval_provider_is_injected(qapp, tmp_path):
    intervals = []

    def provide_interval():
        intervals.append(4321)
        return 4321

    player = PetAnimationPlayer(create_animation_tree(tmp_path), provide_interval)
    assert player.load()
    player.start()

    assert intervals == [4321]
    assert player.blink_timer.interval() == 4321
    player.stop()
