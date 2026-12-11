"""Tiny sample videos, made with ffmpeg, for the video inspector tests.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

import subprocess
from pathlib import Path

from reelfactory.application.sound_checks import SOUND_RATE as FINISHED_SOUND_RATE

WIDTH, HEIGHT, FPS, SECONDS = 64, 96, 10, 2
SOUND_RATE = 8000


def make_video(
    path: Path,
    black: bool = False,
    seconds: float = SECONDS,
    picture_filter: str = "null",
    sound_source: str | None = None,
) -> Path:
    """Write a small video of `seconds` with a sine tone: a moving test picture, or black.

    `picture_filter` is an ffmpeg filter put on the picture, to plant a fault at a known time.
    `sound_source` is an ffmpeg `aevalsrc` expression of `t` that replaces the tone, to plant a
    sound fault, made at the rate of a finished video. The sound is always AAC, as the finisher
    writes it, so the check sees the fault as it would be in a finished video.
    """
    if sound_source is None:
        sound = f"sine=frequency=440:sample_rate={SOUND_RATE}:duration={seconds}"
    else:
        sound = f"aevalsrc={sound_source}:s={FINISHED_SOUND_RATE}:d={seconds}"
    source = "color=c=black:" if black else "testsrc="
    picture = f"{source}size={WIDTH}x{HEIGHT}:rate={FPS}:duration={seconds}"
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
            picture,
            "-f",
            "lavfi",
            "-i",
            sound,
            "-vf",
            picture_filter,
            "-c:a",
            "aac",
            "-pix_fmt",
            "yuv420p",
            "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


def make_still_picture_video(path: Path, picture_filter: str, seconds: float = 3) -> Path:
    """Write a video of one still picture (a frame of `testsrc`) put through a filter, with silence.

    A still picture shows only what `picture_filter` does to it: a push, a fade, or nothing.
    """
    picture = path.with_suffix(".png")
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
            "testsrc=size=540x960:rate=1",
            "-frames:v",
            "1",
            str(picture),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-loop",
            "1",
            "-t",
            str(seconds),
            "-r",
            str(FPS),
            "-i",
            str(picture),
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r={FINISHED_SOUND_RATE}:cl=mono",
            "-vf",
            picture_filter,
            "-pix_fmt",
            "yuv420p",
            "-shortest",
            str(path),
        ],
        check=True,
    )
    return path
