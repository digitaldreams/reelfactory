"""Tests for the Pillow renderer's camera: slides, soft starts, no empty edge, and the hook (B54).

Pictures are made here with Pillow in plain gradients so the part the camera looks at is known.
"""

from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

import pytest
from PIL import Image
from timeline_parts import sheets_of, style_of

from reelfactory.adapters.pillow import PillowRenderer
from reelfactory.application.video_checks import SceneSpan, VideoSeen, hook_motion
from reelfactory.domain.inspection import GreyFrame, VideoFacts
from reelfactory.domain.profile import CheckSettings
from reelfactory.domain.timeline import CameraMove, Timeline, TimelineEntry, Title

WIDTH, HEIGHT, FPS = 270, 480, 20


def gradient_picture(path: Path, size: tuple[int, int]) -> None:
    """Red grows from left to right and green from top to bottom, so each place looks different."""
    width, height = size
    picture = Image.new("RGB", size)
    for x in range(width):
        for y in range(height):
            picture.putpixel((x, y), (x * 255 // (width - 1), y * 255 // (height - 1), 0))
    picture.save(path)


def textured_picture(path: Path, size: tuple[int, int]) -> None:
    """A soft chequered picture: shades 90 and 170 in squares of 30 pixels.

    Why not a gradient: a smooth gradient barely changes in the softly eased first second
    (about 0.08), while a real painting has texture, so the tests need edges to measure.
    """
    picture = Image.new("RGB", size)
    for x in range(size[0]):
        for y in range(size[1]):
            shade = 90 if (x // 30 + y // 30) % 2 else 170
            picture.putpixel((x, y), (shade, shade, shade))
    picture.save(path)


def timeline_with(move: CameraMove, picture: Path, length: float = 5.0) -> Timeline:
    entry = TimelineEntry(
        scene_number=1,
        start=0,
        length=length,
        picture_path=picture,
        voice_path=picture.with_suffix(".wav"),
        camera=move,
    )
    return Timeline(
        width=WIDTH,
        height=HEIGHT,
        fps=FPS,
        text_style=style_of().model_copy(update={"title_height": 5000}),  # off the frame
        sheets=sheets_of(),
        title=Title(text="T", seconds=0.1, fade_out_seconds=0),
        entries=(entry,),
    )


def frames_of(
    move: CameraMove, folder: Path, size: tuple[int, int] = (300, 600)
) -> list[Image.Image]:
    picture = folder / "p.png"
    gradient_picture(picture, size)
    frames_folder = folder / "frames"
    PillowRenderer().draw_frames(timeline_with(move, picture), frames_folder)
    return [load_rgb(path) for path in sorted(frames_folder.glob("frame-*.png"))]


def load_rgb(path: Path) -> Image.Image:
    """Open, convert and close the file, so no test leaves a file open."""
    with Image.open(path) as opened:
        return opened.convert("RGB")


def average_colour(frame: Image.Image) -> tuple[int, int]:
    """The average red and green of the whole frame."""
    pixel = frame.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    assert isinstance(pixel, tuple)
    return pixel[0], pixel[1]


SLIDES = {
    "pan right": ({"across_from": 0.1, "across_to": 0.9}, 0, +1),
    "pan left": ({"across_from": 0.9, "across_to": 0.1}, 0, -1),
    "tilt down": ({"down_from": 0.15, "down_to": 0.85}, 1, +1),
    "tilt up": ({"down_from": 0.85, "down_to": 0.15}, 1, -1),
}


@pytest.mark.parametrize("name", list(SLIDES))
def test_a_slide_shows_a_part_further_in_its_direction_at_its_end_than_at_its_start(
    name: str, tmp_path: Path
) -> None:
    fields, axis, sign = SLIDES[name]
    move = CameraMove.model_validate({"zoom_from": 1.2, "zoom_to": 1.2, "seconds": 2, **fields})

    frames = frames_of(move, tmp_path)
    start, end = average_colour(frames[0]), average_colour(frames[-1])

    assert (end[axis] - start[axis]) * sign > 20


@pytest.mark.parametrize("size", [(300, 600), (900, 600), (300, 1200)])
@pytest.mark.parametrize("name", list(SLIDES))
def test_no_move_shows_an_empty_edge_also_with_a_wider_or_taller_picture(
    name: str, size: tuple[int, int], tmp_path: Path
) -> None:
    """The picture is all one grey: a frame with any other pixel would show beyond the picture."""
    fields, _, _ = SLIDES[name]
    move = CameraMove.model_validate({"zoom_from": 1.2, "zoom_to": 1.2, "seconds": 1, **fields})
    picture = tmp_path / "p.png"
    Image.new("RGB", size, (200, 200, 200)).save(picture)
    PillowRenderer().draw_frames(timeline_with(move, picture, length=1.5), tmp_path / "frames")

    for path in sorted((tmp_path / "frames").glob("frame-*.png")):
        low, high = load_rgb(path).convert("L").getextrema()
        assert (low, high) == (200, 200), path.name


def test_the_corners_of_the_spare_picture_stay_inside_the_picture(
    tmp_path: Path,
) -> None:
    """The four corners of the spare picture: Pillow refuses a box outside the picture."""
    picture = Image.new("RGB", (300, 600), (200, 200, 200))
    for across, down in ((0, 0), (0, 1), (1, 0), (1, 1)):
        move = CameraMove(
            zoom_from=1,
            zoom_to=1.25,
            seconds=1,
            across_from=across,
            across_to=across,
            down_from=down,
            down_to=down,
        )
        path = tmp_path / f"{across}{down}.png"
        picture.save(path)
        # Drawing without an error is the proof: Pillow raises when a box leaves the picture.
        PillowRenderer().draw_frames(timeline_with(move, path, 1.0), tmp_path / f"f{across}{down}")


def test_a_move_starts_and_stops_softly_then_the_picture_holds(tmp_path: Path) -> None:
    move = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=2, across_from=0.1, across_to=0.9)
    frames = frames_of(move, tmp_path)
    reds = [average_colour(frame)[0] for frame in frames]
    steps = [later - earlier for earlier, later in pairwise(reds)]
    seconds_of_move = 2 * FPS

    middle = max(steps[:seconds_of_move])
    assert steps[0] < middle / 2
    assert steps[seconds_of_move - 1] < middle / 2
    assert reds[seconds_of_move] == reds[-1]  # after `seconds` the picture holds still


def test_a_move_without_places_looks_at_the_middle_as_before(tmp_path: Path) -> None:
    move = CameraMove(zoom_from=1.2, zoom_to=1.2, seconds=1)
    frames = frames_of(move, tmp_path)
    red, green = average_colour(frames[0])

    assert abs(red - 127) <= 3
    assert abs(green - 127) <= 3
    assert frames[0].tobytes() == frames[-1].tobytes()


def grey_seen(frames: Sequence[Image.Image]) -> VideoSeen:
    """Small grey frames like the inspector gives the checks."""
    greys = tuple(
        GreyFrame(36, 64, frame.convert("L").resize((36, 64), Image.Resampling.BOX).tobytes())
        for frame in frames
    )
    seconds = len(greys) / FPS
    return VideoSeen(VideoFacts(seconds), greys, FPS, (SceneSpan(1, 0, seconds, seconds),))


@pytest.mark.parametrize("name", list(SLIDES))
def test_b54_a_first_scene_that_pans_or_tilts_has_motion_in_its_first_second(
    name: str, tmp_path: Path
) -> None:
    fields, _, _ = SLIDES[name]
    move = CameraMove.model_validate({"zoom_from": 1.2, "zoom_to": 1.2, "seconds": 4, **fields})

    picture = tmp_path / "p.png"
    textured_picture(picture, (300, 600))
    PillowRenderer().draw_frames(timeline_with(move, picture), tmp_path / "frames")
    frames = [load_rgb(path) for path in sorted((tmp_path / "frames").glob("frame-*.png"))]
    seen = grey_seen(frames)

    assert hook_motion(seen, CheckSettings(min=0.08)) == []
