"""Contract tests for the motion generator port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeMotionGenerator
from reelfactory.domain.project_layout import clip_frame_file_name
from reelfactory.ports.motion_generator import MotionGenerator


@pytest.fixture(params=[FakeMotionGenerator], ids=["fake"])
def motion(request: pytest.FixtureRequest) -> MotionGenerator:
    return request.param()


def test_animate_writes_numbered_frames_and_says_it_made_a_clip(
    motion: MotionGenerator, tmp_path: Path
) -> None:
    picture = tmp_path / "a.png"
    picture.write_bytes(b"picture")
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
    picture.write_bytes(b"picture")
    output = tmp_path / "clips" / "scene-1"
    output.mkdir(parents=True)
    stray = output / clip_frame_file_name(99)
    stray.write_bytes(b"old")

    motion.animate(picture, "slow zoom in", output)

    assert not stray.exists()
