"""Step 2 "done when": `reel make` turns the demo into a watchable video with the real tools.

Marked `real`: it needs `~/mlx-audio` (docs/setup.md section 2), ffmpeg and fribidi,
and runs only with `--real`.
Like the fake end-to-end tests it works on a copy under `tmp_path`, never on the repository.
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

REPO = SHARED_FONTS.parents[1]

runner = CliRunner()

DEMO_FINISH = tomllib.loads((REPO / "profiles" / "demo" / "settings.toml").read_text())["finish"]
DEMO_LOUDNESS_LUFS = DEMO_FINISH["loudness_lufs"]
DEMO_PEAK_LIMIT_DBTP = DEMO_FINISH["true_peak_limit_dbtp"]


def copy_demo_project(root: Path) -> Path:
    """Copy the demo profile, the demo video and the fonts into `root`; return the brief's path."""
    copytree(REPO / "profiles" / "demo", root / "profiles" / "demo")
    copytree(SHARED_FONTS, root / "shared" / "fonts")
    # Only what a person writes. A finished build's job.json, voice/ and work/ would be resumed,
    # and then the real tools would never run.
    video = root / "videos" / "demo"
    copytree(REPO / "videos" / "demo" / "input", video / "input")
    copy2(REPO / "videos" / "demo" / "brief.md", video / "brief.md")
    return root / "videos" / "demo" / "brief.md"


@pytest.mark.real
def test_make_turns_the_demo_into_a_1080x1920_video_with_a_look_sheet_and_report(
    tmp_path: Path,
) -> None:
    brief = copy_demo_project(tmp_path)
    video = brief.parent

    result = runner.invoke(app, ["make", str(brief)])

    # The demo has no warning, so the build is clean.
    report_text = (
        (video / "report.md").read_text(encoding="utf-8") if (video / "report.md").is_file() else ""
    )
    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output + report_text
    finished = video / "output" / "demo-1.mp4"
    assert finished.is_file()
    assert (video / "output" / "demo-1-look.png").is_file()
    # Measured here with ffprobe and ebur128, not by the finisher.
    found = measure(finished)
    assert (found.width, found.height, found.frame_rate) == (1080, 1920, "30/1")  # [video]
    assert abs(found.lufs - DEMO_LOUDNESS_LUFS) <= 1.0, found
    assert found.true_peak <= DEMO_PEAK_LIMIT_DBTP, found
    # The real voice and the real renderer ran in this copy, not in a finished build.
    assert (video / "voice" / "scene-1.wav").is_file()
    assert "output/demo-1.mp4" in report_text
