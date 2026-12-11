"""Tiny sample videos, made with ffmpeg, for the video inspector tests.

Tests import this module by its plain name: pytest puts the `tests` folder on the path.
"""

import subprocess
from pathlib import Path

WIDTH, HEIGHT, FPS, SECONDS = 64, 96, 10, 2
SOUND_RATE = 8000


def make_video(
    path: Path, black: bool = False, seconds: float = SECONDS, picture_filter: str = "null"
) -> Path:
    """Write a small video of `seconds` with a sine tone: a moving test picture, or black.

    `picture_filter` is an ffmpeg filter put on the picture, to plant a fault at a known time.
    """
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
            f"sine=frequency=440:sample_rate={SOUND_RATE}:duration={seconds}",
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
