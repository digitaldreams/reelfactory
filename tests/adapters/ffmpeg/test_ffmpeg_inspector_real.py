"""Real ffmpeg runs for the video inspector: what it sees in videos made on the spot (B60, B91).

Run with `--real`. The contract tests cover the port; these check the values themselves.
"""

import shutil
from pathlib import Path

import pytest
from inspect_parts import FPS, make_video

from reelfactory.adapters.ffmpeg import FfmpegVideoInspector
from reelfactory.application.video_checks import (
    SMALL_FRAME_HEIGHT,
    SMALL_FRAME_WIDTH,
    SceneSpan,
    VideoSeen,
    black_seconds,
    frozen_seconds,
)
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.profile import CheckSettings

pytestmark = pytest.mark.real


def seen_in(video: Path, scenes: tuple[SceneSpan, ...] | None = None) -> VideoSeen:
    """What the Check station would see: by default one scene, moving for the whole video."""
    inspector = FfmpegVideoInspector()
    facts = inspector.measure(video)
    frames = inspector.grey_frames(video, FPS, SMALL_FRAME_WIDTH, SMALL_FRAME_HEIGHT)
    if scenes is None:
        scenes = (SceneSpan(1, 0, facts.seconds, moving_until=facts.seconds),)
    return VideoSeen(facts, frames, FPS, scenes)


def test_b60_a_black_video_is_flagged_black_from_its_start(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "black.mp4", black=True, seconds=2))

    findings = black_seconds(seen, CheckSettings(max=0))

    assert findings == [(1, "black frames from 0.00 s to 2.00 s")]


def test_b60_a_moving_video_is_not_black_or_frozen(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "moving.mp4", seconds=2))

    assert black_seconds(seen, CheckSettings(max=0)) == []
    assert frozen_seconds(seen, CheckSettings(max=0.5)) == []


def test_b60_a_still_video_is_frozen_for_its_whole_length(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "still.mp4", black=True, seconds=2))

    findings = frozen_seconds(seen, CheckSettings(max=1))

    assert findings == [(1, "the picture is frozen from 0.00 s to 2.00 s (2.0 s)")]


def test_b60_a_black_gap_in_the_middle_is_found_at_its_time_and_scene(tmp_path: Path) -> None:
    """Frames 12 to 16 of 10 per second (1.2 s to 1.7 s) are painted black, in scene 2 of 2."""
    gap = "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(n,12,16)'"
    video = make_video(tmp_path / "gap.mp4", seconds=3, picture_filter=gap)
    scenes = (SceneSpan(1, 0, 1, moving_until=1), SceneSpan(2, 1, 3, moving_until=3))

    findings = black_seconds(seen_in(video, scenes), CheckSettings(max=0))

    assert findings == [(2, "black frames from 1.20 s to 1.70 s")]


def test_b60_a_picture_that_freezes_in_the_middle_is_found_at_its_time(tmp_path: Path) -> None:
    """ffmpeg's loop shows one picture 15 frames in a row: 1.5 s, from where the loop starts."""
    freeze = "loop=loop=14:size=1:start=10"
    video = make_video(tmp_path / "freeze.mp4", seconds=3, picture_filter=freeze)

    findings = frozen_seconds(seen_in(video), CheckSettings(max=1))

    assert findings == [(1, "the picture is frozen from 0.90 s to 2.40 s (1.5 s)")]


def test_decision_91_the_sound_has_the_tone_the_video_was_made_with(tmp_path: Path) -> None:
    video = make_video(tmp_path / "tone.mp4", seconds=1)

    sound = FfmpegVideoInspector().sound_samples(video, 8000)

    assert 0.05 < max(sound.samples) <= 1.0


def test_b95_the_inspector_is_not_ready_without_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda program: None)

    with pytest.raises(ToolNotReadyError, match="ffmpeg is not installed"):
        FfmpegVideoInspector().check_ready()
