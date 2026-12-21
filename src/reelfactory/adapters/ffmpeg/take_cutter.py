"""The ffmpeg take cutter: finds the pauses of a voice take and cuts lines out of it (README 123).

The take may be any sound file ffmpeg reads, such as the MP3 a voice website gives.
"""

import re
from pathlib import Path

from reelfactory.adapters.ffmpeg.programs import (
    check_programs_installed,
    run_ffmpeg,
    run_ffprobe,
)
from reelfactory.domain.errors import ToolNotReadyError, UnknownError
from reelfactory.domain.media import Pause, TakeSound

TIMEOUT_SECONDS = 120
SAMPLE_RATE = 24000  # what the other voices give, so the sound mix gets one kind of file
SILENCE_START = re.compile(r"silence_start: (-?[\d.]+)")
SILENCE_END = re.compile(r"silence_end: (-?[\d.]+)")


class FfmpegTakeCutter:
    """Cuts one take with ffmpeg. The wiring fixes it: it is no choice of the profile."""

    def __init__(self, take: Path) -> None:
        self._take = take

    def check_ready(self) -> None:
        """Check the programs are installed and the take is there. Nothing is started."""
        check_programs_installed()
        if not self._take.is_file():
            raise ToolNotReadyError(
                f"there is no voice take at {self._take}",
                "run `reel script` on the brief, paste the text into the voice website, "
                "and save the download there",
            )

    def release(self) -> None:
        """Nothing stays loaded between runs, so there is nothing to let go of."""

    def listen(self, quiet_level: float, shortest_pause_seconds: float) -> TakeSound:
        total_seconds = self._length()
        report = run_ffmpeg(
            [
                "-i",
                str(self._take),
                "-af",
                f"silencedetect=noise={quiet_level}:d={shortest_pause_seconds}",
                "-f",
                "null",
                "-",
            ],
            TIMEOUT_SECONDS,
        )
        return TakeSound(total_seconds=total_seconds, pauses=read_pauses(report, total_seconds))

    def cut(self, start: float, end: float, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(
            [
                "-i",
                str(self._take),
                "-af",
                f"atrim=start={start:.4f}:end={end:.4f},asetpts=PTS-STARTPTS",
                "-ac",
                "1",
                "-ar",
                str(SAMPLE_RATE),
                "-c:a",
                "pcm_s16le",
                str(output_path),
            ],
            TIMEOUT_SECONDS,
        )

    def _length(self) -> float:
        output = run_ffprobe(
            ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(self._take)],
            TIMEOUT_SECONDS,
        )
        try:
            return float(output)
        except ValueError as error:
            raise UnknownError(f"ffprobe gives no length for {self._take.name}") from error


def read_pauses(report: str, total_seconds: float) -> tuple[Pause, ...]:
    """The pauses in what ffmpeg's silence finder wrote: a start line, then an end line, for each.

    A start can come out a hair below zero, and an end a hair past the file, so both are kept
    inside the take. A silence still open when the file ends may have no end line: it ends there.
    """
    starts = [max(0.0, float(found)) for found in SILENCE_START.findall(report)]
    ends = [min(total_seconds, float(found)) for found in SILENCE_END.findall(report)]
    if len(ends) == len(starts) - 1:
        ends.append(total_seconds)
    return tuple(Pause(start=start, end=end) for start, end in zip(starts, ends, strict=True))
