"""The `reel` command through Typer: B83 (each ending its own exit code) and B06 (fast check)."""

import time
from importlib.metadata import version
from pathlib import Path

import pytest
from sample_project import FRONT, GOOD_LINE, SHORT_LINE, build_project, sample_settings
from typer.testing import CliRunner

from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.profile import Profile

runner = CliRunner()

MAKES_NOTHING = "\n[adapters.image_generator.options]\nmake_nothing = true\n"
UNKNOWN_RENDERER = sample_settings().replace(
    '[adapters.renderer]\nuse = "fake"', '[adapters.renderer]\nuse = "magic"'
)
assert "magic" in UNKNOWN_RENDERER  # the replace found its place, or these tests prove nothing


def test_version_flag_prints_the_package_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert result.output.strip() == version("reelfactory")


def test_b83_make_built_clean_exits_0(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN == 0
    assert "Done: 'Coffee hills'" in result.output
    assert (tmp_path / "videos" / "demo" / "report.md").is_file()


def test_b83_make_built_with_things_to_look_at_exits_1(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, SHORT_LINE])

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT == 1
    assert "Done: 'Coffee hills'" in result.output


def test_b83_make_with_a_wrong_brief_exits_2_and_names_the_problem(tmp_path: Path) -> None:
    brief = build_project(tmp_path, front=FRONT.replace('id = "demo"', 'id = "other"'))

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG == 2
    assert "the brief's id is 'other'" in result.output


def test_b83_make_with_a_wrong_profile_exits_2_and_builds_nothing(tmp_path: Path) -> None:
    brief = build_project(tmp_path, settings=UNKNOWN_RENDERER)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "unknown adapter 'magic'" in result.output
    assert "renderer" in result.output
    assert not (tmp_path / "videos" / "demo" / "job.json").exists()


def test_b83_make_with_nothing_usable_exits_3(tmp_path: Path) -> None:
    # Scene 2 has a description to paint, and the fake painter is set to make nothing.
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], sample_settings() + MAKES_NOTHING)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR == 3
    assert "Nothing usable was made" in result.output


@pytest.mark.parametrize("command", ["check", "make"])
def test_a_brief_outside_a_videos_folder_is_a_wrong_brief(tmp_path: Path, command: str) -> None:
    brief = build_project(tmp_path)
    stray = tmp_path / "brief.md"
    stray.write_text(brief.read_text(encoding="utf-8"), encoding="utf-8")

    result = runner.invoke(app, [command, str(stray)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "videos/<id>/brief.md" in result.output


def test_a_missing_brief_is_a_wrong_brief(tmp_path: Path) -> None:
    result = runner.invoke(app, ["check", str(tmp_path / "videos" / "demo" / "brief.md")])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "brief not found" in result.output


def test_check_on_a_good_brief_says_it_is_ready(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert result.output.strip() == "The brief is ready."


def test_check_lists_each_warning_with_its_check_and_scene(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, SHORT_LINE])

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "- words_per_voice_line, scene 2:" in result.output


def test_check_prints_every_error(tmp_path: Path) -> None:
    brief = build_project(tmp_path, front=FRONT.replace('id = "demo"', 'id = "other"'))
    text = brief.read_text(encoding="utf-8").replace("input/ship.png", "input/missing.png")
    brief.write_text(text, encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "the brief's id is 'other'" in result.output
    assert "image 'input/missing.png' was not found" in result.output


def test_check_with_a_wrong_profile_exits_2(tmp_path: Path) -> None:
    brief = build_project(tmp_path, settings='language = "en"\n')

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "settings.toml" in result.output


def test_check_with_an_unknown_adapter_name_exits_2(tmp_path: Path) -> None:
    brief = build_project(tmp_path, settings=UNKNOWN_RENDERER)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "unknown adapter 'magic'" in result.output


def test_b06_check_on_a_12_scene_brief_is_fast_and_builds_no_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[Profile] = []

    def spy_on_building(profile: Profile) -> None:
        built.append(profile)

    monkeypatch.setattr("reelfactory.wiring.build_tools", spy_on_building)
    brief = build_project(tmp_path, [GOOD_LINE] * 12)

    started = time.perf_counter()
    result = runner.invoke(app, ["check", str(brief)])
    seconds = time.perf_counter() - started

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert built == []
    assert seconds < 5
