"""Contract tests for the video finisher port: the fake and, marked `real`, ffmpeg."""

from pathlib import Path

import pytest
from finish_parts import targets_of, write_frames, write_tone

from reelfactory.adapters.fakes import FakeVideoFinisher
from reelfactory.adapters.ffmpeg import FfmpegVideoFinisher
from reelfactory.ports.video_finisher import VideoFinisher

FPS = 10
SECONDS = 1  # long enough for loudness to be measured (0.4 seconds is its shortest block)


@pytest.fixture(
    params=[FakeVideoFinisher, pytest.param(FfmpegVideoFinisher, marks=pytest.mark.real)],
    ids=["fake", "ffmpeg"],
)
def finisher(request: pytest.FixtureRequest) -> VideoFinisher:
    return request.param()


def test_finish_writes_the_video(finisher: VideoFinisher, tmp_path: Path) -> None:
    frames = tmp_path / "frames"
    write_frames(frames, FPS * SECONDS, width=64, height=96)
    audio = tmp_path / "audio.wav"
    write_tone(audio, SECONDS, amplitude=0.1)
    output = tmp_path / "out" / "video.mp4"

    finisher.finish(frames, audio, output, FPS, targets_of())

    assert output.is_file()
