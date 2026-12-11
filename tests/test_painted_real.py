"""Step 3 "done when": `reel make` turns a descriptions-only brief into a watchable video (T3.5).

Marked `real`: it needs Draw Things (HTTP API server, `flux_3_klein_i4x.ckpt` and the Wan
model `wan_v2.2_5b_ti2v_q8p.ckpt`), Strata
(`inkling-2-mini-sq-10` listed, loaded or not), Ollama with phonon, ffmpeg and fribidi, and
runs only with `--real`. It works on a copy under `tmp_path`, so the pictures are painted
again, never taken from a finished build.
"""

import tomllib
from pathlib import Path
from shutil import copy2, copytree

import pytest
from finish_parts import measure
from sample_project import SHARED_FONTS
from typer.testing import CliRunner

from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Job, PictureDescription, PictureOption, Station
from reelfactory.domain.project_layout import CLIP_FRAMES_GLOB, clip_folder_name

REPO = SHARED_FONTS.parents[1]

runner = CliRunner()

PAINTED_SETTINGS = tomllib.loads((REPO / "profiles" / "painted" / "settings.toml").read_text())
LOUDNESS_LUFS = PAINTED_SETTINGS["finish"]["loudness_lufs"]
PEAK_LIMIT_DBTP = PAINTED_SETTINGS["finish"]["true_peak_limit_dbtp"]
OPTIONS = PAINTED_SETTINGS["pictures"]["options"]


def copy_painted_project(root: Path) -> Path:
    """Copy the painted profile, the fonts and the brief into `root`; return the brief's path.

    Only what a person writes: a finished build's job.json and pictures would be resumed, and
    then the real painter and checker would never run.
    """
    copytree(REPO / "profiles" / "painted", root / "profiles" / "painted")
    copytree(SHARED_FONTS, root / "shared" / "fonts")
    video = root / "videos" / "painted"
    video.mkdir(parents=True)
    copy2(REPO / "videos" / "painted" / "brief.md", video / "brief.md")
    return video / "brief.md"


@pytest.mark.real
def test_make_paints_the_descriptions_and_builds_a_1080x1920_video(tmp_path: Path) -> None:
    brief = copy_painted_project(tmp_path)
    video = brief.parent

    result = runner.invoke(app, ["make", str(brief)])

    report_text = (
        (video / "report.md").read_text(encoding="utf-8") if (video / "report.md").is_file() else ""
    )
    # A near pass or a closest pick is a build with things to look at, not a failure.
    assert result.exit_code in (
        ExitCode.BUILT_CLEAN,
        ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT,
    ), result.output + report_text
    finished = video / "output" / "painted-1.mp4"
    assert finished.is_file()
    assert (video / "output" / "painted-1-look.png").is_file()
    found = measure(finished)
    assert (found.width, found.height, found.frame_rate) == (1080, 1920, "30/1")  # [video]
    assert abs(found.lufs - LOUDNESS_LUFS) <= 1.0, found
    assert found.true_peak <= PEAK_LIMIT_DBTP, found
    assert "output/painted-1.mp4" in report_text

    job = Job.model_validate_json((video / "job.json").read_bytes())
    for scene in job.brief.scenes:
        record = job.record_for(scene.number, Station.PICTURES)
        assert record is not None
        assert record.picture_options, f"scene {scene.number} has no picture options"
        assert record.result.startswith("pictures/")
        assert (video / record.result).is_file()
    assert_the_hook_moves(video)
    assert_the_hook_painted_every_main_option(job)
    assert_the_checker_judged_every_chosen_picture(job)
    assert_other_scenes_stopped_at_the_first_pass(job)
    assert_the_report_and_exit_code_match_the_job(job, report_text, result.exit_code)


def assert_the_hook_moves(video: Path) -> None:
    """The brief gives scene 1 a Motion line, so Wan made a clip of it (T4.1b)."""
    frames = list((video / clip_folder_name(1)).glob(CLIP_FRAMES_GLOB))
    assert len(frames) > 1, "scene 1 has no clip frames"


def assert_the_hook_painted_every_main_option(job: Job) -> None:
    """The hook paints every main option, whatever passes, so the vision model can rank them."""
    hook = job.record_for(1, Station.PICTURES)
    assert hook is not None
    painted_main = [
        option
        for option in hook.picture_options
        if option.painted and option.from_description == PictureDescription.MAIN
    ]
    assert len(painted_main) == OPTIONS


def chosen_option(job: Job, scene_number: int) -> PictureOption:
    record = job.record_for(scene_number, Station.PICTURES)
    assert record is not None
    return next(option for option in record.picture_options if option.file == record.result)


def assert_the_checker_judged_every_chosen_picture(job: Job) -> None:
    """Strata really answered: a chosen picture has answers and none is "no readable answer"."""
    for scene in job.brief.scenes:
        chosen = chosen_option(job, scene.number)
        assert chosen.answers, f"scene {scene.number}: the checker gave no answers"
        assert all(answer.answer is not None for answer in chosen.answers), (
            f"scene {scene.number}: the checker left a question unanswered"
        )


def assert_other_scenes_stopped_at_the_first_pass(job: Job) -> None:
    """B11: after a main option passes, a scene other than the hook paints no more main options."""
    for scene in job.brief.scenes:
        if scene.number == 1:
            continue
        record = job.record_for(scene.number, Station.PICTURES)
        assert record is not None
        painted_main = [
            option
            for option in record.picture_options
            if option.painted and option.from_description == PictureDescription.MAIN
        ]
        for earlier in painted_main[:-1]:
            assert not earlier.passed, f"scene {scene.number} painted on after a pass"


def assert_the_report_and_exit_code_match_the_job(
    job: Job, report_text: str, exit_code: int
) -> None:
    """Every flag is a report line with its scene; clean exactly when no flag and no warning."""
    for flag in job.flags:
        where = "whole video" if flag.scene_number is None else f"scene {flag.scene_number}"
        assert f"- Weak result, {where}, {flag.station}:" in report_text
    for scene in job.brief.scenes:
        chosen = chosen_option(job, scene.number)
        if not chosen.passed:
            assert f"- Weak result, scene {scene.number}, pictures:" in report_text
            for answer in chosen.answers:
                if answer.answer is False:
                    assert f"missed: {answer.question}" in report_text
    clean = not job.flags and not job.warnings
    expected = ExitCode.BUILT_CLEAN if clean else ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert exit_code == expected
