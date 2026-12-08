"""Contract tests for the motion generator port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeMotionGenerator
from reelfactory.ports.motion_generator import MotionGenerator


@pytest.fixture(params=[FakeMotionGenerator], ids=["fake"])
def motion(request: pytest.FixtureRequest) -> MotionGenerator:
    return request.param()


def test_animate_writes_the_clip(motion: MotionGenerator, tmp_path: Path) -> None:
    picture = tmp_path / "a.png"
    picture.write_bytes(b"picture")
    output = tmp_path / "clips" / "scene-1.mp4"
    motion.animate(picture, "slow zoom in", output)
    assert output.is_file()
