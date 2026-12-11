"""Contract tests for the video inspector port: the fake and, marked `real`, ffmpeg."""

from pathlib import Path

import pytest
from inspect_parts import FPS, HEIGHT, SECONDS, WIDTH, make_video

from reelfactory.adapters.fakes import FakeVideoInspector
from reelfactory.adapters.ffmpeg import FfmpegVideoInspector
from reelfactory.domain.errors import UnknownError
from reelfactory.ports.video_inspector import VideoInspector

SOUND_RATE = 8000


@pytest.fixture(
    params=[FakeVideoInspector, pytest.param(FfmpegVideoInspector, marks=pytest.mark.real)],
    ids=["fake", "ffmpeg"],
)
def inspector(request: pytest.FixtureRequest) -> VideoInspector:
    if request.param is FakeVideoInspector:
        return FakeVideoInspector(seconds=SECONDS)
    return request.param()


@pytest.fixture
def video(inspector: VideoInspector, tmp_path: Path) -> Path:
    """A video file: a real one for ffmpeg, and for the fake any file, which it never reads."""
    if isinstance(inspector, FakeVideoInspector):
        path = tmp_path / "video.mp4"
        path.write_bytes(b"a video")
        return path
    return make_video(tmp_path / "video.mp4")


def test_decision_91_measure_gives_the_length(inspector: VideoInspector, video: Path) -> None:
    facts = inspector.measure(video)

    assert facts.seconds == pytest.approx(SECONDS, abs=0.1)


def test_decision_91_grey_frames_come_at_the_asked_rate_and_size(
    inspector: VideoInspector, video: Path
) -> None:
    frames = inspector.grey_frames(video, FPS, WIDTH // 2, HEIGHT // 2)

    assert len(frames) == pytest.approx(FPS * SECONDS, abs=1)
    assert {(frame.width, frame.height) for frame in frames} == {(WIDTH // 2, HEIGHT // 2)}


def test_decision_91_the_sound_comes_at_the_asked_rate(
    inspector: VideoInspector, video: Path
) -> None:
    sound = inspector.sound_samples(video, SOUND_RATE)

    assert sound.rate == SOUND_RATE
    assert len(sound.samples) == pytest.approx(SOUND_RATE * SECONDS, rel=0.05)


def test_decision_91_a_frame_is_saved_as_a_picture(
    inspector: VideoInspector, video: Path, tmp_path: Path
) -> None:
    picture = tmp_path / "frames" / "moment.png"

    inspector.save_frame(video, 1.0, picture)

    assert picture.is_file()


def test_decision_91_a_video_that_is_not_there_is_an_unknown_error(
    inspector: VideoInspector, tmp_path: Path
) -> None:
    missing = tmp_path / "nothing.mp4"

    with pytest.raises(UnknownError):
        inspector.measure(missing)
    with pytest.raises(UnknownError):
        inspector.grey_frames(missing, FPS, WIDTH, HEIGHT)
    with pytest.raises(UnknownError):
        inspector.sound_samples(missing, SOUND_RATE)
    with pytest.raises(UnknownError):
        inspector.save_frame(missing, 0, tmp_path / "moment.png")
