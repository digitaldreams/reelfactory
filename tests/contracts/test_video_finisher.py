"""Contract tests for the video finisher port."""

from pathlib import Path

import pytest

from reelfactory.adapters.fakes import FakeVideoFinisher
from reelfactory.ports.video_finisher import VideoFinisher


@pytest.fixture(params=[FakeVideoFinisher], ids=["fake"])
def finisher(request: pytest.FixtureRequest) -> VideoFinisher:
    return request.param()


def test_finish_writes_the_video(finisher: VideoFinisher, tmp_path: Path) -> None:
    frames = tmp_path / "frames"
    frames.mkdir()
    (frames / "frame-1.png").write_bytes(b"frame")
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"audio")
    output = tmp_path / "out" / "video.mp4"
    finisher.finish(frames, audio, output)
    assert output.is_file()
