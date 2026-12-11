"""Contract tests for the motion generator port."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from reelfactory.adapters.drawthings import DrawThingsMotionGenerator
from reelfactory.adapters.fakes import FakeMotionGenerator
from reelfactory.domain.project_layout import clip_frame_file_name
from reelfactory.ports.motion_generator import MotionGenerator


def small_wan() -> DrawThingsMotionGenerator:
    """Small sizes and few frames keep the real clip quick (it still takes about a minute)."""
    return DrawThingsMotionGenerator(
        width=256, height=448, wan_width=256, wan_height=448, frames=25
    )


@pytest.fixture(
    params=[
        FakeMotionGenerator,
        pytest.param(small_wan, marks=pytest.mark.real),
    ],
    ids=["fake", "drawthings"],
)
def motion(request: pytest.FixtureRequest) -> MotionGenerator:
    return request.param()


def write_a_picture(path: Path) -> None:
    """A real picture, because the real tool reads it."""
    picture = Image.new("RGB", (256, 448), (200, 220, 180))
    ImageDraw.Draw(picture).ellipse((60, 100, 200, 240), fill=(190, 40, 50))
    picture.save(path)


def test_animate_writes_numbered_frames_and_says_it_made_a_clip(
    motion: MotionGenerator, tmp_path: Path
) -> None:
    picture = tmp_path / "a.png"
    write_a_picture(picture)
    output = tmp_path / "clips" / "scene-1"

    assert motion.animate(picture, "slow zoom in", output) is True

    frames = sorted(output.glob("*.jpg"))
    assert len(frames) > 1
    assert [frame.name for frame in frames] == [
        clip_frame_file_name(number) for number in range(len(frames))
    ]


def test_animate_removes_the_frames_of_an_earlier_clip(
    motion: MotionGenerator, tmp_path: Path
) -> None:
    picture = tmp_path / "a.png"
    write_a_picture(picture)
    output = tmp_path / "clips" / "scene-1"
    output.mkdir(parents=True)
    stray = output / clip_frame_file_name(99)
    stray.write_bytes(b"old")

    motion.animate(picture, "slow zoom in", output)

    assert not stray.exists()
