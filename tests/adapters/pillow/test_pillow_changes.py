"""A scene that changes in steps cuts to its next picture at that second (README 134)."""

from pathlib import Path

from PIL import Image
from test_pillow_frames import (
    FIRST_GREY,
    HEIGHT,
    WIDTH,
    draw,
    frame_at,
    pixel_at,
    scene,
    timeline_of,
)

from reelfactory.domain.timeline import HeldPicture


def test_134_the_scene_cuts_to_each_changed_picture_on_its_second(tmp_path: Path) -> None:
    after = tmp_path / "after.png"
    Image.new("RGB", (WIDTH, HEIGHT), (200, 200, 200)).save(after)
    entry = scene(tmp_path, 1, 0.0, FIRST_GREY).model_copy(
        update={"changes": (HeldPicture(picture_path=after, start=0.5),)}
    )

    frames = draw(timeline_of(entry), tmp_path)

    middle = (WIDTH // 2, HEIGHT - 5)
    assert pixel_at(frame_at(frames, 0.4), middle)[0] == FIRST_GREY
    assert pixel_at(frame_at(frames, 0.5), middle)[0] == 200
