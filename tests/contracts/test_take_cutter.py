"""Contract tests for the take cutter port: the fake and, marked `real`, ffmpeg."""

from pathlib import Path

import pytest
from spoken_wav import write_wav

from reelfactory.adapters.fakes import FakeTakeCutter
from reelfactory.adapters.ffmpeg import FfmpegTakeCutter
from reelfactory.domain.errors import ToolNotReadyError, UnknownError
from reelfactory.domain.media import Pause, TakeSound
from reelfactory.ports.take_cutter import TakeCutter

QUIET = 0.012


@pytest.fixture(
    params=[FakeTakeCutter, pytest.param(FfmpegTakeCutter, marks=pytest.mark.real)],
    ids=["fake", "ffmpeg"],
)
def kind(request: pytest.FixtureRequest) -> type[FakeTakeCutter] | type[FfmpegTakeCutter]:
    return request.param


@pytest.fixture
def cutter(kind: type[FakeTakeCutter] | type[FfmpegTakeCutter], tmp_path: Path) -> TakeCutter:
    """A take of 4 seconds: 1 s of sound, 1 s quiet, 1 s of sound, 0.3 s quiet, 0.7 s of sound."""
    take = tmp_path / "take.wav"
    if kind is FakeTakeCutter:
        pauses = (Pause(start=1, end=2), Pause(start=3, end=3.3))
        take.write_text(TakeSound(total_seconds=4, pauses=pauses).model_dump_json())
    else:
        write_wav(
            take,
            [("tone", 1), ("silence", 1), ("tone", 1), ("silence", 0.3), ("tone", 0.7)],
        )
    return kind(take)


def test_the_long_pauses_and_the_length_are_heard(cutter: TakeCutter) -> None:
    sound = cutter.listen(QUIET, 0.6)

    assert sound.total_seconds == pytest.approx(4, abs=0.02)
    assert [(pause.start, pause.end) for pause in sound.pauses] == [
        (pytest.approx(1, abs=0.02), pytest.approx(2, abs=0.02))
    ]


def test_a_shorter_limit_hears_the_short_pause_too(cutter: TakeCutter) -> None:
    assert len(cutter.listen(QUIET, 0.2).pauses) == 2


def test_a_cut_writes_its_file_in_a_new_folder(cutter: TakeCutter, tmp_path: Path) -> None:
    output = tmp_path / "voice" / "scene-1.wav"

    cutter.cut(0, 1.1, output)

    assert output.stat().st_size > 0


def test_a_take_that_is_there_is_ready_and_releases_safely(cutter: TakeCutter) -> None:
    cutter.check_ready()
    cutter.release()
    cutter.release()


def test_a_missing_take_is_not_ready_and_a_broken_one_is_an_unknown_error(
    kind: type[FakeTakeCutter] | type[FfmpegTakeCutter], tmp_path: Path
) -> None:
    broken = tmp_path / "broken.mp3"
    broken.write_bytes(b"no sound")

    with pytest.raises(ToolNotReadyError, match="no voice take"):
        kind(tmp_path / "nothing.mp3").check_ready()
    with pytest.raises(UnknownError):
        kind(broken).listen(QUIET, 0.6)
