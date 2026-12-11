"""Real ffmpeg runs for the video inspector: what it sees in videos made on the spot (B60, B91).

Run with `--real`. The contract tests cover the port; these check the values themselves.
"""

import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from finding_pairs import pairs
from inspect_parts import FPS, make_still_picture_video, make_video
from PIL import Image

from reelfactory.adapters.ffmpeg import FfmpegVideoInspector
from reelfactory.application.sound_checks import (
    SOUND_RATE,
    audio_click,
    audio_clipping,
    hook_voice,
)
from reelfactory.application.video_checks import (
    SMALL_FRAME_HEIGHT,
    SMALL_FRAME_WIDTH,
    SceneSpan,
    VideoSeen,
    black_seconds,
    empty_frame,
    frozen_seconds,
    held_view,
    hook_motion,
    hook_pop_in,
    jump,
    odd_frame,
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
    sound = inspector.sound_samples(video, SOUND_RATE)
    return VideoSeen(facts, frames, FPS, scenes, sound=sound)


def test_b60_a_black_video_is_flagged_black_from_its_start(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "black.mp4", black=True, seconds=2))

    findings = black_seconds(seen, CheckSettings(max=0))

    assert pairs(findings) == [(1, "black frames from 0.00 s to 2.00 s")]


def test_b60_a_moving_video_is_not_black_or_frozen(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "moving.mp4", seconds=2))

    assert black_seconds(seen, CheckSettings(max=0)) == []
    assert frozen_seconds(seen, CheckSettings(max=0.5)) == []


def test_b60_a_still_video_is_frozen_for_its_whole_length(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "still.mp4", black=True, seconds=2))

    findings = frozen_seconds(seen, CheckSettings(max=1))

    assert pairs(findings) == [(1, "the picture is frozen from 0.00 s to 2.00 s (2.0 s)")]


def test_b60_a_black_gap_in_the_middle_is_found_at_its_time_and_scene(tmp_path: Path) -> None:
    """Frames 12 to 16 of 10 per second (1.2 s to 1.7 s) are painted black, in scene 2 of 2."""
    gap = "drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(n,12,16)'"
    video = make_video(tmp_path / "gap.mp4", seconds=3, picture_filter=gap)
    scenes = (SceneSpan(1, 0, 1, moving_until=1), SceneSpan(2, 1, 3, moving_until=3))

    findings = black_seconds(seen_in(video, scenes), CheckSettings(max=0))

    assert pairs(findings) == [(2, "black frames from 1.20 s to 1.70 s")]


def test_b60_a_picture_that_freezes_in_the_middle_is_found_at_its_time(tmp_path: Path) -> None:
    """ffmpeg's loop shows one picture 15 frames in a row: 1.5 s, from where the loop starts."""
    freeze = "loop=loop=14:size=1:start=10"
    video = make_video(tmp_path / "freeze.mp4", seconds=3, picture_filter=freeze)

    findings = frozen_seconds(seen_in(video), CheckSettings(max=1))

    assert pairs(findings) == [(1, "the picture is frozen from 0.90 s to 2.40 s (1.5 s)")]


WHITE_FROM_FRAME_12 = "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(n,12)'"
WHITE_ON_FRAME_12 = "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='eq(n,12)'"


def test_b60_a_sudden_change_in_a_real_video_is_a_jump_at_its_time(tmp_path: Path) -> None:
    """A black picture turns white from frame 12 of 10 per second: 1.2 s."""
    video = make_video(
        tmp_path / "jump.mp4", black=True, seconds=3, picture_filter=WHITE_FROM_FRAME_12
    )

    findings = jump(seen_in(video), CheckSettings())

    assert [(scene, text.split(" (")[0]) for scene, text in pairs(findings)] == [
        (1, "one-frame jump at 1.20 s")
    ]


def test_b60_a_box_that_appears_at_once_is_a_jump_unless_a_label_is_planned_there(
    tmp_path: Path,
) -> None:
    """A label pops in: a white box fills the lower half of a black picture from 1.2 s."""
    box = "drawbox=x=0:y=ih/2:w=iw:h=ih/2:color=white:t=fill:enable='gte(n,12)'"
    video = make_video(tmp_path / "label.mp4", black=True, seconds=3, picture_filter=box)
    seen = seen_in(video)
    planned = replace(seen, planned_changes=(1.2,))

    assert len(jump(seen, CheckSettings())) == 1
    assert jump(planned, CheckSettings()) == []


def test_b60_one_white_frame_in_a_real_video_is_an_odd_frame_not_a_jump(tmp_path: Path) -> None:
    video = make_video(
        tmp_path / "odd.mp4", black=True, seconds=3, picture_filter=WHITE_ON_FRAME_12
    )
    seen = seen_in(video)

    assert [text.split(" (")[0] for _, text in pairs(odd_frame(seen, CheckSettings()))] == [
        "one odd frame at 1.20 s"
    ]
    assert jump(seen, CheckSettings()) == []


def test_b60_a_black_real_video_is_empty_and_one_held_view(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "plain.mp4", black=True, seconds=3))

    empty = empty_frame(seen, CheckSettings(max=0.65))
    held = held_view(seen, CheckSettings(max=2))

    assert [(scene, text[:4]) for scene, text in pairs(empty)] == [(1, "100%")]
    assert pairs(held) == [(1, "one view held for 3.0 s from 0.00 s with no big change")]


def test_b60_a_moving_real_video_has_something_in_it_and_no_fault(tmp_path: Path) -> None:
    seen = seen_in(make_video(tmp_path / "moving.mp4", seconds=2))

    assert empty_frame(seen, CheckSettings(max=0.65)) == []
    assert odd_frame(seen, CheckSettings()) == []


def test_b60_a_step_in_the_sound_is_a_click_at_its_time(tmp_path: Path) -> None:
    video = make_video(
        tmp_path / "click.mp4", seconds=2, sound_source="'0.1*sin(2*PI*220*t)+0.3*gte(t,1.2)'"
    )

    findings = audio_click(seen_in(video), CheckSettings())

    assert len(findings) == 1
    assert findings[0].message.startswith("audio click at 1.20 s")


def test_b60_a_clean_tone_has_no_click_or_clipping(tmp_path: Path) -> None:
    video = make_video(tmp_path / "tone.mp4", seconds=2, sound_source="'0.3*sin(2*PI*220*t)'")
    seen = seen_in(video)

    assert audio_click(seen, CheckSettings()) == []
    assert audio_clipping(seen, CheckSettings()) == []


def test_b60_a_tone_cut_flat_at_full_scale_is_clipping_from_its_start(tmp_path: Path) -> None:
    video = make_video(
        tmp_path / "clipped.mp4", seconds=2, sound_source="'clip(3*sin(2*PI*220*t),-1,1)'"
    )

    findings = audio_clipping(seen_in(video), CheckSettings())

    # Loose on purpose: AAC priming moves the first full-scale sample to about 0.01 s, not 0.00 s.
    assert findings[0].message.startswith("audio clipping at 0.0")


def test_b54_a_voice_after_a_second_of_silence_starts_late(tmp_path: Path) -> None:
    video = make_video(
        tmp_path / "late.mp4", seconds=3, sound_source="'0.3*sin(2*PI*220*t)*gte(t,1)'"
    )

    findings = hook_voice(seen_in(video), CheckSettings(max=0.5))

    assert pairs(findings) == [(1, "the voice starts late, at 1.00 s, the most is 0.50 s")]


def test_b54_a_tone_from_the_first_moment_is_a_voice_at_once(tmp_path: Path) -> None:
    video = make_video(tmp_path / "early.mp4", seconds=2)

    assert hook_voice(seen_in(video), CheckSettings(max=0.5)) == []
    assert hook_motion(seen_in(video), CheckSettings(min=0.08)) == []


def test_decision_91_the_sound_has_the_tone_the_video_was_made_with(tmp_path: Path) -> None:
    video = make_video(tmp_path / "tone.mp4", seconds=1)

    sound = FfmpegVideoInspector().sound_samples(video, 8000)

    assert 0.05 < max(sound.samples) <= 1.0


def test_b95_the_inspector_is_not_ready_without_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda program: None)

    with pytest.raises(ToolNotReadyError, match="ffmpeg is not installed"):
        FfmpegVideoInspector().check_ready()


# A push in on a still picture, the way a scene's camera moves from its first frame.
ZOOM_PUSH = (
    "scale=w='2*trunc(540*(1+0.1*t/3)/2)':h='2*trunc(960*(1+0.1*t/3)/2)':eval=frame,crop=540:960"
)


def test_b54_a_camera_push_on_a_complete_first_frame_does_not_pop_in_and_moves(
    tmp_path: Path,
) -> None:
    seen = seen_in(make_still_picture_video(tmp_path / "push.mp4", ZOOM_PUSH))

    assert hook_pop_in(seen, CheckSettings(max=4.0)) == []
    assert hook_motion(seen, CheckSettings(min=0.08)) == []


def test_b54_a_picture_that_fades_in_from_black_is_still_filling_in(tmp_path: Path) -> None:
    video = make_still_picture_video(tmp_path / "fade.mp4", ZOOM_PUSH + ",fade=t=in:d=0.4")

    findings = hook_pop_in(seen_in(video), CheckSettings(max=4.0))

    assert [scene for scene, _ in pairs(findings)] == [1]
    assert "still filling in" in findings[0].message


def test_b54_a_still_opening_does_not_move_in_the_first_second(tmp_path: Path) -> None:
    seen = seen_in(make_still_picture_video(tmp_path / "still.mp4", "null"))

    assert [scene for scene, _ in pairs(hook_motion(seen, CheckSettings(min=0.08)))] == [1]


def make_stepped_video(path: Path, frames: int) -> Path:
    """A 30 fps video where frame `n` is one plain grey, its own level: 100 + n."""
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=black:size=64x96:rate=30:duration={frames / 30}",
            "-vf",
            "format=gray,geq=lum='100+N',format=yuv420p",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "0",
            str(path),
        ],
        check=True,
    )
    return path


def grey_of_saved_frame(video: Path, at_seconds: float, picture: Path) -> int:
    FfmpegVideoInspector().save_frame(video, at_seconds, picture)
    with Image.open(picture) as saved:
        grey = saved.convert("L").getpixel((32, 48))
    assert isinstance(grey, int)
    return grey


@pytest.mark.parametrize("frame", [62, 65, 100])
def test_b61_saving_the_moment_of_a_frame_gives_that_frame_not_the_next(
    tmp_path: Path, frame: int
) -> None:
    """A moment such as 2.0667 s is not rounded up to 2.067 s, which would pass the frame.

    ffmpeg gives the first frame at or after the time. So the frame's own grey is read from half
    a frame before its time, and the next frame's from half a frame after: no rounding matters.
    """
    video = make_stepped_video(tmp_path / "stepped.mp4", frames=120)

    its_own = grey_of_saved_frame(video, (frame - 0.5) / 30, tmp_path / "own.png")
    at_its_moment = grey_of_saved_frame(video, frame / 30, tmp_path / "moment.png")
    the_next = grey_of_saved_frame(video, (frame + 0.5) / 30, tmp_path / "next.png")

    assert its_own != the_next  # the levels tell the frames apart
    assert at_its_moment == its_own
