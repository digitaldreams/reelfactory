"""The Claude art reviewer against a stand-in program, so no real Claude is called.

The stand-in is a small Python script that writes its arguments to a file, prints what the test
wants and exits with the code the test wants.
"""

import json
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import cast

import pytest

from reelfactory.adapters.claude import ClaudeArtReviewer
from reelfactory.adapters.claude.art_reviewer import SHOW_SHEETS_LINE, reset_time
from reelfactory.domain.errors import TemporaryError, ToolNotReadyError, UnknownError

SHEET = Path("/videos/a/sheet.jpg")
REFERENCE = Path("/shared/reference.jpg")
NOW = datetime(2026, 12, 12, 1, 17, tzinfo=timezone(timedelta(hours=6)))


def stand_in(tmp_path: Path, out: str = "", err: str = "", code: int = 0, sleep: float = 0) -> Path:
    """A program that records its arguments, prints `out` and `err`, and exits with `code`."""
    script = tmp_path / "fake-claude"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys, time\n"
        f"open({str(tmp_path / 'arguments.json')!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        "import os\n"
        f"open({str(tmp_path / 'folder.txt')!r}, 'w').write(os.getcwd())\n"
        f"time.sleep({sleep})\n"
        f"sys.stdout.write({out!r})\n"
        f"sys.stderr.write({err!r})\n"
        f"sys.exit({code})\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def reviewer(program: Path, timeout_seconds: float = 30) -> ClaudeArtReviewer:
    return ClaudeArtReviewer(str(program), timeout_seconds, now=lambda: NOW)


def test_it_gives_the_answer_text(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out='{"scores": {}}\n'))

    assert claude.review(SHEET, REFERENCE, "judge") == '{"scores": {}}'


def test_it_passes_the_exact_arguments(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="ok"))

    claude.review(SHEET, REFERENCE, "judge it")

    arguments = json.loads((tmp_path / "arguments.json").read_text(encoding="utf-8"))
    shown = SHOW_SHEETS_LINE.format(sheet=SHEET, reference=REFERENCE)
    assert arguments == [
        "-p",
        shown + "judge it",
        "--tools",
        "Read",
        "--allowedTools",
        "Read",
        "--strict-mcp-config",
        "--output-format",
        "text",
    ]
    assert str(SHEET) in shown
    assert str(REFERENCE) in shown


def test_it_runs_in_a_neutral_folder_outside_the_project(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="ok"))

    claude.review(SHEET, REFERENCE, "p")

    folder = Path((tmp_path / "folder.txt").read_text(encoding="utf-8")).resolve()
    project = Path(__file__).resolve().parents[3]
    assert folder != project
    assert project not in folder.parents
    assert not folder.exists()  # the temporary folder is cleaned up afterwards


def test_an_empty_answer_is_nothing(tmp_path: Path) -> None:
    assert reviewer(stand_in(tmp_path, out="  \n")).review(SHEET, REFERENCE, "p") is None


def test_b93_a_usage_limit_names_the_reset_time_and_does_not_wait(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="You've hit your limit · resets 1:30am", code=1))

    with pytest.raises(TemporaryError) as raised:
        claude.review(SHEET, REFERENCE, "p")

    assert raised.value.retry_at == NOW.replace(hour=1, minute=30)


def test_b93_a_limit_reported_on_the_error_channel_counts_too(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, err="Claude usage limit reached. resets 3pm", code=1))

    with pytest.raises(TemporaryError) as raised:
        claude.review(SHEET, REFERENCE, "p")

    assert raised.value.retry_at == NOW.replace(hour=15, minute=0)


def test_b93_a_usage_limit_without_a_time_leaves_the_wait_to_the_manager(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="You are out of usage credits", code=1))

    with pytest.raises(TemporaryError) as raised:
        claude.review(SHEET, REFERENCE, "p")

    assert raised.value.retry_at is None


def test_a_long_answer_that_mentions_a_limit_is_an_answer(tmp_path: Path) -> None:
    long_answer = "The new sheet hit your limit of patience. " * 100
    assert len(long_answer) > 3000

    answer = reviewer(stand_in(tmp_path, out=long_answer)).review(SHEET, REFERENCE, "p")

    assert answer == long_answer.strip()


def test_reset_time_is_the_next_one_on_the_clock() -> None:
    assert reset_time("resets 1:30am", NOW) == NOW.replace(hour=1, minute=30)
    assert reset_time("resets at 1am", NOW) == NOW.replace(day=13, hour=1, minute=0)
    assert reset_time("resets 12pm", NOW) == NOW.replace(hour=12, minute=0)
    assert reset_time("resets 12:05am", NOW) == NOW.replace(day=13, hour=0, minute=5)
    assert reset_time("no time here", NOW) is None


def test_a_timeout_is_a_temporary_error(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, sleep=5), timeout_seconds=0.5)

    with pytest.raises(TemporaryError) as raised:
        claude.review(SHEET, REFERENCE, "p")

    assert raised.value.retry_at is None


def test_a_failure_with_no_output_is_nothing(tmp_path: Path) -> None:
    assert reviewer(stand_in(tmp_path, code=1)).review(SHEET, REFERENCE, "p") is None


def test_a_failure_with_a_message_is_an_unknown_error(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, err="boom: bad flag\n", code=2))

    with pytest.raises(UnknownError, match=r"code 2:\nboom: bad flag"):
        claude.review(SHEET, REFERENCE, "p")


def test_a_missing_command_is_not_ready_with_a_fix(tmp_path: Path) -> None:
    claude = reviewer(tmp_path / "no-such-claude")

    with pytest.raises(ToolNotReadyError) as ready:
        claude.check_ready()
    with pytest.raises(ToolNotReadyError) as review:
        claude.review(SHEET, REFERENCE, "p")

    assert "install Claude Code" in ready.value.fix_hint
    assert "install Claude Code" in review.value.fix_hint


def test_b95_ready_when_the_command_is_found_and_nothing_is_run(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="x"))

    claude.check_ready()

    assert not (tmp_path / "arguments.json").exists()


@pytest.mark.parametrize("timeout", [0, -1])
def test_a_timeout_that_is_not_more_than_zero_is_refused(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout_seconds"):
        ClaudeArtReviewer("claude", timeout)


@pytest.mark.parametrize("command", ["", 5, None])
def test_a_command_that_is_not_a_name_is_refused(command: object) -> None:
    with pytest.raises(ValueError, match="command"):
        ClaudeArtReviewer(cast(str, command))  # a profile file can hold any value


def test_a_reset_time_exactly_now_is_tomorrow() -> None:
    assert reset_time("resets 1:17am", NOW) == NOW.replace(day=13, hour=1, minute=17)


def test_a_limit_message_of_exactly_the_longest_length_is_an_answer(tmp_path: Path) -> None:
    message = "You've hit your limit"
    reply = message + "x" * (3000 - len(message))
    assert len(reply) == 3000

    answer = reviewer(stand_in(tmp_path, out=reply)).review(SHEET, REFERENCE, "p")

    assert answer == reply


def test_a_failure_with_output_only_on_stdout_raises_with_it(tmp_path: Path) -> None:
    claude = reviewer(stand_in(tmp_path, out="it broke on stdout", code=3))

    with pytest.raises(UnknownError, match=r"code 3:\nit broke on stdout"):
        claude.review(SHEET, REFERENCE, "p")


def test_a_failure_keeps_only_the_last_twelve_lines(tmp_path: Path) -> None:
    lines = [f"line {number}" for number in range(1, 21)]
    claude = reviewer(stand_in(tmp_path, err="\n".join(lines), code=2))

    with pytest.raises(UnknownError) as raised:
        claude.review(SHEET, REFERENCE, "p")

    assert str(raised.value).endswith("\n".join(lines[-12:]))
    assert "line 8\n" not in str(raised.value)
    assert "line 9" in str(raised.value)
