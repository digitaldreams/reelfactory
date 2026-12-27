"""Start a local server program, wait until it answers, and stop it without leaving anything.

Adapters that run a program of their own (ComfyUI, mlx-audio) need the same care, and adapters
may not import each other, so the care lives here once (decision 148). This package imports
nothing from the project: each adapter turns `LocalServerError` into its own words.

Everything the program writes goes into one temporary folder, so stopping it leaves nothing
behind. The folder and the process are noted on the object the moment each exists: an error or
Ctrl+C at any moment, also in the middle of starting, is cleaned up by `stop()`.
"""

import http.client
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

STOP_WAIT_SECONDS = 10.0  # how long a stopping program may take before it is killed
START_POLL_SECONDS = 0.1  # the pause between two questions while the program starts
LOG_LINES_IN_AN_ERROR = 12  # how much of the log an error carries
ASK_SECONDS = 30.0  # the limit of one question: a silent program never hangs the engine


class LocalServerError(Exception):
    """The program could not be started, or never answered.

    `reason` is plain words that the adapter puts after its tool's name. `log_end` is the last
    lines of the program's log, empty when there is none.
    """

    def __init__(self, reason: str, log_end: str = "") -> None:
        super().__init__(reason)
        self.reason = reason
        self.log_end = log_end


class CannotStartError(LocalServerError):
    """The system refused to start the command (it is not there, or not allowed)."""


class DidNotAnswerError(LocalServerError):
    """The program ended before it answered, or did not answer in time."""


class LocalServer:
    """Owns one program process and its temporary folder."""

    def __init__(
        self,
        temp_prefix: str,
        log_name: str,
        start_timeout_seconds: float,
        sleep: Callable[[float], None],
    ) -> None:
        self._temp_prefix = temp_prefix
        self._log_name = log_name
        self._start_timeout_seconds = start_timeout_seconds
        self._sleep = sleep
        self._process: subprocess.Popen[bytes] | None = None
        self._folder: Path | None = None

    @property
    def folder(self) -> Path | None:
        """The temporary folder, or None when nothing is started."""
        return self._folder

    def make_folder(self) -> Path:
        """Make the temporary folder, so the adapter can fill it before the start.

        It stops first, so an earlier folder (and its program) is never lost.
        """
        self.stop()
        self._folder = Path(tempfile.mkdtemp(prefix=self._temp_prefix))
        return self._folder

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(
        self,
        command: Sequence[str],
        working_folder: Path,
        environment: Mapping[str, str],
        answer_url: str,
    ) -> None:
        """Start the command and wait until `answer_url` answers.

        `make_folder()` must be called first. Raises CannotStartError or DidNotAnswerError, and
        has stopped the program first.
        """
        if self._folder is None:
            raise RuntimeError("make_folder() must be called before start()")
        try:
            with (self._folder / self._log_name).open("wb") as log:
                self._process = subprocess.Popen(
                    command,
                    cwd=working_folder,
                    env={**os.environ, **environment},
                    stdin=subprocess.DEVNULL,
                    stdout=log,  # a file, never a pipe nobody reads
                    stderr=subprocess.STDOUT,
                    # Same process group on purpose: when the Terminal window closes, the system
                    # ends the whole group, so a program of up to 12 GB cannot be left running.
                    # Ctrl+C reaches it too, which is harmless: `stop()` still cleans up.
                )
        except OSError as error:
            self.stop()
            raise CannotStartError(str(error)) from error
        self._wait_until_it_answers(answer_url)

    def log_end(self, lines: int) -> str:
        """The last `lines` lines of the program's log."""
        if self._folder is None:
            return ""
        log = self._folder / self._log_name
        text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
        return "\n".join(text.strip().splitlines()[-lines:])

    def stop(self) -> None:
        """End the program and delete its folder. Raises nothing, safe to call twice."""
        process, self._process = self._process, None
        folder, self._folder = self._folder, None
        try:
            if process is not None:
                _end(process)
        finally:  # a second Ctrl+C while the program is ending must still delete the folder
            if folder is not None:
                # ignore_errors: an undeletable folder must not hide the error that led here
                shutil.rmtree(folder, ignore_errors=True)

    def _wait_until_it_answers(self, answer_url: str) -> None:
        deadline = time.monotonic() + self._start_timeout_seconds
        while True:
            if self._process is None or self._process.poll() is not None:
                self._fail("ended before it answered")
            if time.monotonic() >= deadline:
                self._fail(f"did not answer in {self._start_timeout_seconds:g} seconds")
            time_left = max(deadline - time.monotonic(), 0.01)
            if _it_answers(answer_url, min(ASK_SECONDS, time_left)):
                return
            self._sleep(START_POLL_SECONDS)

    def _fail(self, reason: str) -> None:
        log_end = self.log_end(LOG_LINES_IN_AN_ERROR)
        self.stop()
        raise DidNotAnswerError(reason, log_end)


def find_free_port() -> int:
    """Ask the system for a free port by binding port 0."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _it_answers(url: str, timeout_seconds: float) -> bool:
    """True when the address answers: the program is up."""
    try:
        with urllib.request.urlopen(url, timeout=timeout_seconds):
            return True
    except OSError, http.client.HTTPException:  # not listening yet, or a half answer
        return False


def _end(process: subprocess.Popen[bytes]) -> None:
    """Terminate, wait, then kill. Never raises."""
    try:
        process.terminate()
        try:
            process.wait(timeout=STOP_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    except ProcessLookupError:
        return  # it ended by itself in the meantime: that is what we wanted
