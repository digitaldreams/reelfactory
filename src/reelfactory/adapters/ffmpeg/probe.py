"""Asking ffprobe what a video or a picture file holds."""

import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from reelfactory.adapters.ffmpeg.programs import run_ffprobe
from reelfactory.domain.errors import UnknownError


@dataclass(frozen=True)
class PictureFacts:
    """The size and frame rate of a video's picture, and how long the file plays."""

    width: int
    height: int
    fps: Fraction
    seconds: float


def probe_picture(path: Path, timeout_seconds: float) -> PictureFacts:
    """Read the first picture stream of a video file, or of a single picture file."""
    output = run_ffprobe(
        [
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate:format=duration",
            "-of",
            "json",
            str(path),
        ],
        timeout_seconds,
    )
    try:
        answer = json.loads(output)
        stream = answer["streams"][0]
        return PictureFacts(
            width=int(stream["width"]),
            height=int(stream["height"]),
            fps=Fraction(stream["r_frame_rate"]),
            seconds=float(answer["format"].get("duration", 0)),
        )
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as error:
        raise UnknownError(
            f"ffprobe's answer about {path.name} cannot be read: {output}"
        ) from error
