"""Measuring loudness with ffmpeg's `loudnorm`, and the filter that corrects it (README 64, 66)."""

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from reelfactory.adapters.ffmpeg.programs import run_ffmpeg
from reelfactory.domain.errors import UnknownError
from reelfactory.domain.media import FinishTargets

# How far the loudness may swing inside the video, in LU. loudnorm needs a value; 11 is its own
# default, and the linear correction never changes the range, so it is not a taste of ours.
LOUDNESS_RANGE = 11

# The AAC encoder adds up to about this much to a true peak, so the correction aims this far under
# the target (README decision 66). Bursty speech-like sound went from -2.1 to -0.6 dBTP in AAC.
AAC_PEAK_HEADROOM_DB = 1.5

_REPORT = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)


@dataclass(frozen=True)
class Loudness:
    """What loudnorm measured: the numbers its second pass needs, and the two we check."""

    integrated_lufs: float
    true_peak_dbtp: float
    range_lu: float
    threshold_lufs: float
    offset_lu: float


def measure_loudness(path: Path, targets: FinishTargets, timeout_seconds: float) -> Loudness:
    """Play the sound of `path` through loudnorm, which prints what it measured."""
    report = run_ffmpeg(
        [
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-af",
            f"{_loudnorm_aims(targets)}:print_format=json",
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
            range_lu=float(values["input_lra"]),
            threshold_lufs=float(values["input_thresh"]),
            offset_lu=float(values["target_offset"]),
        )
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise UnknownError(f"ffmpeg's loudness report cannot be read: {found.group(0)}") from error
    if not all(math.isfinite(number) for number in vars(loudness).values()):
        raise UnknownError(
            "the sound has no loudness to measure: it is silent or shorter than 0.4 seconds"
        )
    return loudness


def correction_filter(measured: Loudness, targets: FinishTargets) -> str:
    """The loudnorm filter for the second pass: one steady gain, worked out from the measurement.

    `linear=true` keeps the sound's own dynamics; plain (dynamic) loudnorm squeezes them.
    """
    return (
        f"{_loudnorm_aims(targets)}:measured_I={measured.integrated_lufs}"
        f":measured_TP={measured.true_peak_dbtp}:measured_LRA={measured.range_lu}"
        f":measured_thresh={measured.threshold_lufs}"
        f":offset={measured.offset_lu}:linear=true"
    )


def _loudnorm_aims(targets: FinishTargets) -> str:
    """The start of every loudnorm filter: where the sound should end up, with the AAC headroom."""
    aimed_peak = targets.true_peak_dbtp - AAC_PEAK_HEADROOM_DB
    return f"loudnorm=I={targets.loudness_lufs}:TP={aimed_peak}:LRA={LOUDNESS_RANGE}"
