"""Running ffmpeg and ffprobe as programs, and turning their trouble into the domain's errors."""

import shutil
import subprocess
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
INSTALL_FFMPEG = "install it: `brew install ffmpeg`"
LINES_OF_OUTPUT_IN_AN_ERROR = 12


def check_programs_installed() -> None:
    """Raise ToolNotReadyError, with the fix, when ffmpeg or ffprobe is not on the PATH.

    Only the PATH is looked at (README decision 48): nothing is started.
    """
    for program in (FFMPEG, FFPROBE):
        if shutil.which(program) is None:
            raise ToolNotReadyError(f"{program} is not installed", INSTALL_FFMPEG)


def _run(arguments: list[str], timeout_seconds: float) -> subprocess.CompletedProcess[str]:
    """Run one program and return its finished run.

    `arguments` is a list, never a shell line, so a file name with spaces needs no quoting.
    A run that takes too long is a TemporaryError (the manager retries); a program that
    fails is an UnknownError that shows the end of its output.
    """
    name = Path(arguments[0]).name
    try:
        completed = subprocess.run(
            arguments,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError as error:
        raise ToolNotReadyError(f"{name} is not installed", INSTALL_FFMPEG) from error
    except subprocess.TimeoutExpired as error:
        raise TemporaryError(f"{name} did not finish in {timeout_seconds:g} seconds") from error
    if completed.returncode != 0:
        raise UnknownError(
            f"{name} failed with code {completed.returncode}:\n{_last_lines(completed.stderr)}"
        )
    return completed


def run_ffprobe(arguments: list[str], timeout_seconds: float) -> str:
    """Run ffprobe and return what it printed, which is where it gives its answer."""
    return _run([FFPROBE, *arguments], timeout_seconds).stdout


def run_ffmpeg(arguments: list[str], timeout_seconds: float) -> str:
    """Run ffmpeg and return what it reported on its error channel, which is where it talks.

    It runs quietly, never waits for a keypress, and overwrites its output file.
    """
    start = [FFMPEG, "-hide_banner", "-nostdin", "-y"]
    return _run([*start, *arguments], timeout_seconds).stderr


def _last_lines(text: str) -> str:
    lines = text.strip().splitlines()
    return "\n".join(lines[-LINES_OF_OUTPUT_IN_AN_ERROR:])
