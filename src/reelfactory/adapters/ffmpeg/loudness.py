"""Measuring loudness and true peak with ffmpeg's `loudnorm` (README 64, 66)."""

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from reelfactory.adapters.ffmpeg.programs import run_ffmpeg
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.media import FinishTargets

# loudnorm needs a loudness range to run; 11 is its own default. Only the measurement is used.
LOUDNESS_RANGE = 11

_REPORT = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


@dataclass(frozen=True)
class Loudness:
    """What loudnorm measured: the two numbers the finisher checks."""

    integrated_lufs: float
    true_peak_dbtp: float


def measure_loudness(path: Path, targets: FinishTargets, timeout_seconds: float) -> Loudness:
    """Play the sound of `path` through loudnorm, which prints what it measured."""
    report = run_ffmpeg(
        [
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-af",
            f"loudnorm=I={targets.loudness_lufs}:TP={targets.true_peak_dbtp}:LRA={LOUDNESS_RANGE}"
            ":print_format=json",
            "-f",
            "null",
            "-",
        ],
        timeout_seconds,
    )
    return parse_loudnorm_report(report)


def parse_loudnorm_report(ffmpeg_output: str) -> Loudness:
    """Find loudnorm's JSON block among the lines ffmpeg wrote, and read it.

    Raises UnknownError when there is none, or when the sound is silent or shorter than one
    loudness block (0.4 seconds): loudnorm then prints `-inf`, and there is nothing to correct.
    """
    found = _REPORT.search(ffmpeg_output)
    if found is None:
        raise UnknownError(
            f"ffmpeg gave no loudness report. Its output ended:\n{ffmpeg_output[-400:]}"
        )
    try:
        values = json.loads(found.group(0))
        loudness = Loudness(
            integrated_lufs=float(values["input_i"]),
            true_peak_dbtp=float(values["input_tp"]),
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise UnknownError(f"ffmpeg's loudness report cannot be read: {found.group(0)}") from error
    if not all(math.isfinite(number) for number in vars(loudness).values()):
        raise UnknownError(
            "the sound has no loudness to measure: it is silent or shorter than 0.4 seconds"
        )
    return loudness
