"""Tests for the drawn effects: light, steam, rain and an arriving thing (README 132)."""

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

from reelfactory.domain.effects import Arrival, Effects, EffectsLook, LightWakes, Rain, Steam
from reelfactory.domain.route import Place
from reelfactory.domain.timeline import CameraMove

LOOK = EffectsLook(
    night_colour="#404040",
    glow_colour="#FF0000",
    light_seconds=0.4,
    steam_colour="#FFFFFF",
    rain_colour="#FFFFFF",
    landing_height=100,
    landing_seconds=0.2,
)
GREY = (FIRST_GREY, FIRST_GREY, FIRST_GREY)


def frames_of(folder: Path, effects: Effects, camera: CameraMove | None = None) -> Path:
    entry = scene(folder, 1, 0.0, FIRST_GREY).model_copy(update={"effects": effects})
    if camera is not None:
        entry = entry.model_copy(update={"camera": camera})
    return draw(timeline_of(entry), folder)


def changed_box(frame: Image.Image) -> tuple[int, int, int, int] | None:
    """The box around every pixel that is clearly brighter than the plain painting."""
    brighter = [255 if level > FIRST_GREY + 6 else 0 for level in range(256)]
    return frame.convert("L").point(brighter).getbbox()


def test_the_picture_is_dark_until_the_light_wakes_and_lit_near_the_lamp_first(
    tmp_path: Path,
) -> None:
    lamp, far = Place(40, 60), (WIDTH - 5, HEIGHT - 5)
    frames = frames_of(tmp_path, Effects(look=LOOK, lights=(LightWakes(lamps=(lamp,), start=0.4),)))
    near = (40, 60)

    dark, waking, lit = (frame_at(frames, seconds) for seconds in (0.35, 0.5, 0.95))

    assert pixel_at(dark, near)[1] == pixel_at(dark, far)[1] == round(FIRST_GREY * 0x40 / 255)
    assert pixel_at(waking, near)[0] > pixel_at(waking, far)[0] + 50
    assert pixel_at(lit, far) == GREY
    assert pixel_at(lit, near)[0] > FIRST_GREY  # its own warm shine


def test_steam_rises_from_its_place_and_moves(tmp_path: Path) -> None:
    steam = Steam(place=Place(135, 400), width=60, start=0.0)
    frames = frames_of(tmp_path, Effects(look=LOOK, steam=(steam,)))

    early, late = frame_at(frames, 0.5), frame_at(frames, 0.9)
    box = changed_box(late)

    assert box is not None
    assert box[3] <= 402
    assert box[0] > 60
    assert box[2] < 210
    assert early.tobytes() != late.tobytes()


def test_rain_falls_only_inside_its_area(tmp_path: Path) -> None:
    corners = (Place(0, 0), Place(130, 0), Place(130, 200), Place(0, 200))
    frames = frames_of(tmp_path, Effects(look=LOOK, rain=(Rain(corners=corners, start=0.0),)))

    first, second = frame_at(frames, 0.5), frame_at(frames, 0.6)
    box = changed_box(first)

    assert box is not None
    assert box[2] <= 132
    assert box[3] <= 202
    assert first.tobytes() != second.tobytes()


def arrival(folder: Path) -> Effects:
    Image.new("RGBA", (40, 40), (255, 255, 255, 255)).save(folder / "cup.png")
    landing = Arrival(picture_path=folder / "cup.png", place=Place(135, 300), width=40, start=0.5)
    return Effects(look=LOOK, arrivals=(landing,))


def test_a_thing_arrives_from_above_and_stands_on_its_place(tmp_path: Path) -> None:
    frames = frames_of(tmp_path, arrival(tmp_path))

    before, falling, landed = (frame_at(frames, seconds) for seconds in (0.45, 0.6, 0.95))
    in_the_air = changed_box(falling)

    assert changed_box(before) is None
    assert in_the_air is not None
    assert in_the_air[3] < 295
    box = changed_box(landed)
    assert box is not None
    assert abs(box[3] - 300) <= 1
    assert abs((box[0] + box[2]) / 2 - 135) <= 1


def test_the_camera_moves_the_painting_and_its_effects_together(tmp_path: Path) -> None:
    zoomed = CameraMove(zoom_from=2, zoom_to=2, seconds=1)

    box = changed_box(frame_at(frames_of(tmp_path, arrival(tmp_path), zoomed), 0.95))

    # At zoom 2 around the middle (135, 240) a foot at y 300 is seen at 240 + 2 * 60.
    assert box is not None
    assert abs(box[3] - 360) <= 2
    assert abs(box[2] - box[0] - 80) <= 2


def test_a_scene_without_effects_is_the_plain_painting(tmp_path: Path) -> None:
    frames = draw(timeline_of(scene(tmp_path, 1, 0.0, FIRST_GREY)), tmp_path)

    assert pixel_at(frame_at(frames, 0.95), (100, 100)) == GREY
