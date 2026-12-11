"""The Claude art reviewer: runs `claude -p`, allowed only to read the two sheet pictures.

The owner chose Claude for its art judgement, knowing the sheets leave the Mac and use the owner's
Claude usage (README 99). Claude Code runs as a program, so no new library is needed.

The profile's options (all optional):
- `command`: the Claude Code program; "claude" is found on the PATH.
- `timeout_seconds`: how long one review may take before it counts as stuck.
"""

import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError

INSTALL_CLAUDE = "install Claude Code and log in: run `claude` once and sign in"
# Only Read exists (`--tools`) and only Read is pre-approved (`--allowedTools`): the reviewer may
# look at the two pictures and do nothing else. `--strict-mcp-config` with no config loads no
# MCP servers.
ONLY_TOOL = "Read"
# This line is protocol, not taste: it shows Claude's Read tool where the two pictures are.
# Like the Strata format lines it is an instruction to the tool, so it says nothing about the
# review itself. The review prompt that follows is the profile's text, in the profile's language.
SHOW_SHEETS_LINE = (
    "Use the Read tool to look at these two pictures:\n"
    "1. the new video's sheet: {sheet}\n"
    "2. the reference video's sheet: {reference}\n\n"
)
# A usage-limit reply is short. A long answer may talk about "limits" without being one.
LONGEST_LIMIT_REPLY = 3000
USAGE_LIMIT = re.compile(r"hit your [\w\s-]*limit|out of usage credits|usage limit reached", re.I)
RESET_TIME = re.compile(r"resets\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)", re.I)
LINES_OF_OUTPUT_IN_AN_ERROR = 12


def local_now() -> datetime:
    """The time now on the Mac's clock, with its timezone, as the reset time is told in it."""
    return datetime.now().astimezone()


def is_usage_limit(reply: str) -> bool:
    """True when the reply is the short message Claude gives when the usage limit is reached."""
    return len(reply) < LONGEST_LIMIT_REPLY and USAGE_LIMIT.search(reply) is not None


def reset_time(reply: str, now: datetime) -> datetime | None:
    """The next moment the reply's "resets 1:30am" names on `now`'s clock, or None."""
    found = RESET_TIME.search(reply)
    if found is None:
        return None
    hour = int(found.group(1)) % 12 + (12 if found.group(3).lower() == "pm" else 0)
    minute = int(found.group(2) or 0)
    moment = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if moment <= now:
        moment += timedelta(days=1)
    return moment


class ClaudeArtReviewer:
    """Asks Claude Code about the two sheets and hands back its answer text as it came."""

    def __init__(
        self,
        command: str = "claude",
        timeout_seconds: float = 1200,
        *,
        now: Callable[[], datetime] = local_now,
    ) -> None:
        if not isinstance(command, str) or not command:
            raise ValueError("option 'command' must be the name of the Claude Code program")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int | float):
            raise ValueError("option 'timeout_seconds' must be a number")
        if timeout_seconds <= 0:
            raise ValueError("option 'timeout_seconds' must be more than 0")
        self._command = command
        self._timeout_seconds = timeout_seconds
        self._now = now

    def check_ready(self) -> None:
        """Only look for the program on the PATH: a test review would use up the owner's usage."""
        if shutil.which(self._command) is None:
            raise ToolNotReadyError(f"{self._command} is not installed", INSTALL_CLAUDE)

    def release(self) -> None:
        """Nothing stays loaded: each review is a program that ends."""

    def review(self, sheet_path: Path, reference_sheet_path: Path, prompt: str) -> str | None:
        shown = SHOW_SHEETS_LINE.format(sheet=sheet_path, reference=reference_sheet_path)
        completed = self._run(shown + prompt)
        reply = completed.stdout.strip()
        everything_said = f"{completed.stdout}\n{completed.stderr}"
        if is_usage_limit(everything_said):
            raise TemporaryError(
                "the Claude usage limit is reached", reset_time(everything_said, self._now())
            )
        if completed.returncode != 0:
            if not reply and not completed.stderr.strip():
                return None
            lines = (completed.stderr.strip() or reply).splitlines()
            raise UnknownError(
                f"{self._command} failed with code {completed.returncode}:\n"
                + "\n".join(lines[-LINES_OF_OUTPUT_IN_AN_ERROR:])
            )
        return reply or None

    def _run(self, full_prompt: str) -> subprocess.CompletedProcess[str]:
        """Run Claude in a fresh empty folder, so it loads none of this project's notes."""
        with tempfile.TemporaryDirectory(prefix="reelfactory-review-") as neutral_folder:
            return self._run_in(full_prompt, Path(neutral_folder))

    def _run_in(self, full_prompt: str, folder: Path) -> subprocess.CompletedProcess[str]:
        arguments = [
            self._command,
            "-p",
            full_prompt,
            "--tools",
            ONLY_TOOL,
            "--allowedTools",
            ONLY_TOOL,
            "--strict-mcp-config",
            "--output-format",
            "text",
        ]
        try:
            return subprocess.run(
                arguments,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=self._timeout_seconds,
                check=False,
                cwd=folder,
            )
        except FileNotFoundError as error:
            raise ToolNotReadyError(f"{self._command} is not installed", INSTALL_CLAUDE) from error
        except subprocess.TimeoutExpired as error:
            raise TemporaryError(
                f"{self._command} did not answer in {self._timeout_seconds:g} seconds"
            ) from error
