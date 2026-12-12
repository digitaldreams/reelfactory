"""Step 1 "done when": `reel make` runs every station on the sample, and a failure notifies.

Every test works on a copy of the repo's real sample profile and sample video under `tmp_path`,
so the repository itself is never written to.
"""

import json
from pathlib import Path
from shutil import copy2, copytree

from sample_project import SAMPLE_PROFILE, SHARED_FONTS
from typer.testing import CliRunner

from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode

REPO = SAMPLE_PROFILE.parents[1]
NOTIFICATION_MARK = "[reelfactory notification]"

runner = CliRunner()


def copy_sample_project(root: Path, extra_settings: str = "") -> Path:
    """Copy the real sample profile and video into `root` and return the brief's path.

    `extra_settings` is added at the end of the profile's settings.toml.
    """
    copytree(SAMPLE_PROFILE, root / "profiles" / "sample")
    copytree(SHARED_FONTS, root / "shared" / "fonts")
    # Only what the repo tracks: a local build's job.json and outputs would be resumed.
    video = root / "videos" / "sample"
    copytree(REPO / "videos" / "sample" / "input", video / "input")
    copy2(REPO / "videos" / "sample" / "brief.md", video / "brief.md")
    settings = root / "profiles" / "sample" / "settings.toml"
    settings.write_text(settings.read_text(encoding="utf-8") + extra_settings, encoding="utf-8")
    return root / "videos" / "sample" / "brief.md"


def test_check_says_the_sample_brief_is_ready(tmp_path: Path) -> None:
    brief = copy_sample_project(tmp_path)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert "The brief is ready." in result.output


def test_b43_check_fails_a_moving_scene_that_has_a_person(tmp_path: Path) -> None:
    brief = copy_sample_project(tmp_path)
    text = brief.read_text(encoding="utf-8")
    assert "- Motion: mist drifts" in text
    brief.write_text(text.replace("- Picture: ", "- Picture: A woman, ", 1), encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "a moving scene has no people" in result.output


def test_b80_b82_make_runs_every_station_and_writes_the_four_part_report(tmp_path: Path) -> None:
    brief = copy_sample_project(tmp_path)
    video = brief.parent

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    job = json.loads((video / "job.json").read_text(encoding="utf-8"))
    stations = {record["station"] for record in job["records"]}
    assert stations == {"pictures", "voice", "motion", "render", "check", "review", "report"}
    assert (video / "output" / "sample-1.mp4").is_file()
    report = (video / "report.md").read_text(encoding="utf-8")
    for part in ("## Done", "## Look at", "## Art review", "## For a human", "Run time:"):
        assert part in report
    # The spoken line, with the number in words, reaches the report.
    assert "one hundred and forty years ago" in report
    assert report.rstrip().endswith("Watch it, then post it yourself.")  # B82


def made_file_times(video: Path) -> dict[Path, int]:
    """Modification time of every file the stations made, to see whether a rerun touched any."""
    folders = ("pictures", "voice", "clips", "output")
    return {
        path: path.stat().st_mtime_ns
        for folder in folders
        for path in sorted((video / folder).rglob("*"))
        if path.is_file()
    }


def test_a_second_make_makes_nothing_new_and_still_exits_0(tmp_path: Path) -> None:
    brief = copy_sample_project(tmp_path)
    runner.invoke(app, ["make", str(brief)])
    first_times = made_file_times(brief.parent)
    assert first_times  # the first run made something to compare

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert made_file_times(brief.parent) == first_times


def test_step_1_done_when_a_forced_failure_notifies_you(tmp_path: Path) -> None:
    makes_nothing = "\n[adapters.image_generator.options]\nmake_nothing = true\n"
    brief = copy_sample_project(tmp_path, extra_settings=makes_nothing)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "Nothing usable was made" in result.output
    assert NOTIFICATION_MARK in result.stderr
    assert "Nothing usable was made" in result.stderr


def test_b95_a_tool_that_is_not_ready_stops_the_run_and_only_prints(tmp_path: Path) -> None:
    not_ready = '\n[adapters.renderer.options]\nnot_ready = "install the renderer"\n'
    brief = copy_sample_project(tmp_path, extra_settings=not_ready)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "install the renderer" in result.output
    assert NOTIFICATION_MARK not in result.stderr
    assert not (brief.parent / "job.json").exists()  # B95: nothing is made


def copy_sample_project_with_unsayable_number(tmp_path: Path) -> Path:
    """The sample project, with a number in a line that the English normalizer cannot say."""
    brief = copy_sample_project(tmp_path)
    text = brief.read_text(encoding="utf-8")
    too_big = text.replace("140 years ago, brought", "1,000,000,000,000 years ago, brought")
    brief.write_text(too_big, encoding="utf-8")
    return brief


def test_a_number_the_normalizer_cannot_say_ends_make_with_exit_2_naming_it(tmp_path: Path) -> None:
    brief = copy_sample_project_with_unsayable_number(tmp_path)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "1,000,000,000,000" in result.output


def test_check_does_not_find_a_number_the_voice_cannot_say(tmp_path: Path) -> None:
    """README 42, 60: `reel check` builds only the renderer, so it cannot know."""
    brief = copy_sample_project_with_unsayable_number(tmp_path)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert "The brief is ready." in result.output
