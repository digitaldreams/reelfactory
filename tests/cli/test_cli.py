"""The `reel` command through Typer: B83 (each ending its own exit code) and B06 (fast check)."""

import json
import re
import time
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import pytest
from sample_project import FRONT, GOOD_LINE, SHORT_LINE, all_fake_settings, build_project
from typer.testing import CliRunner

from reelfactory import wiring
from reelfactory.cli import app
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.profile import Profile, ToolPort
from reelfactory.ports.renderer import Renderer

runner = CliRunner()

MAKES_NOTHING = "\n[adapters.image_generator.options]\nmake_nothing = true\n"
UNKNOWN_RENDERER = all_fake_settings().replace(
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
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], all_fake_settings() + MAKES_NOTHING)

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


def test_b128_check_reads_a_post_toml_that_is_there_and_names_its_problems(
    tmp_path: Path,
) -> None:
    brief = build_project(tmp_path, front=FRONT.replace('id = "demo"', 'id = "other"'))
    post = brief.parent / "post.toml"
    post.write_text('[facebook]\ntext = "ok"\ntitel = "x"\n', encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "the brief's id is 'other'" in result.output
    assert 'post.toml: "facebook.titel" is not a known name' in result.output


def test_b128_check_with_a_good_post_toml_is_ready(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])
    (brief.parent / "post.toml").write_text('[facebook]\ntext = "ok"\n', encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN


def test_b128_check_names_broken_toml_with_its_line(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])
    (brief.parent / "post.toml").write_text("a = 1\nb = = 2\n", encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "line 2" in result.output


def test_b128_check_does_not_mind_a_missing_post_toml_or_an_old_post_md(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])
    (brief.parent / "post.md").write_text("## Facebook Reel\n", encoding="utf-8")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN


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


BANGLA_LABEL = "\u0995\u09ab\u09bf"  # "coffee"


def pillow_renderer_settings() -> str:
    """The sample settings with the real Pillow renderer in place of the fake."""
    fake = '[adapters.renderer]\nuse = "fake"'
    settings = all_fake_settings()
    assert fake in settings  # the replace must find its place, or these tests prove nothing
    return settings.replace(fake, '[adapters.renderer]\nuse = "pillow"')


def bangla_label_brief(tmp_path: Path, font: str) -> Path:
    """A project with the real Pillow renderer, the given font and a scene with a Bangla label."""
    settings = pillow_renderer_settings().replace("fonts/InterDisplay-Bold.ttf", font)
    brief = build_project(tmp_path, [GOOD_LINE], settings)
    text = brief.read_text(encoding="utf-8")
    brief.write_text(
        text.replace(f"- Line: {GOOD_LINE}\n", f"- Line: {GOOD_LINE}\n- Text: {BANGLA_LABEL}\n"),
        encoding="utf-8",
    )
    return brief


def test_b05_check_warns_about_a_bangla_label_when_the_font_is_inter(tmp_path: Path) -> None:
    brief = bangla_label_brief(tmp_path, "fonts/InterDisplay-Bold.ttf")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "- font_cannot_draw, scene 1:" in result.output
    assert "'\u0995' (BENGALI LETTER KA)" in result.output


def test_b05_check_does_not_warn_about_the_same_label_with_hind_siliguri(tmp_path: Path) -> None:
    brief = bangla_label_brief(tmp_path, "fonts/HindSiliguri-Bold.ttf")

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert result.output.strip() == "The brief is ready."


def test_b06_check_on_a_12_scene_brief_is_fast_and_builds_only_the_renderer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[Profile] = []
    renderers_built: list[Profile] = []
    build_renderer = wiring.build_renderer

    def spy_on_building(profile: Profile) -> None:
        built.append(profile)

    def spy_on_building_the_renderer(profile: Profile) -> Renderer:
        renderers_built.append(profile)
        return build_renderer(profile)

    monkeypatch.setattr("reelfactory.wiring.build_tools", spy_on_building)
    monkeypatch.setattr("reelfactory.wiring.build_renderer", spy_on_building_the_renderer)
    brief = build_project(tmp_path, [GOOD_LINE] * 12)

    started = time.perf_counter()
    result = runner.invoke(app, ["check", str(brief)])
    seconds = time.perf_counter() - started

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert built == []
    assert len(renderers_built) == 1
    assert seconds < 5


def test_b07_check_does_not_show_timing_warnings(tmp_path: Path) -> None:
    """README 55: a timing check needs the timeline, which `reel check` never builds."""
    always_warns = "\n[checks.still_seconds]\non = true\nmax = 0.1\n"
    brief = build_project(tmp_path, settings=all_fake_settings() + always_warns)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert result.output.strip() == "The brief is ready."


def not_ready(port: str, fix: str) -> str:
    return f'\n[adapters.{port}.options]\nnot_ready = "{fix}"\n'


def test_check_is_not_stopped_by_a_renderer_that_is_not_ready(tmp_path: Path) -> None:
    """README 60: `reel check` makes no readiness check, so a stopped tool never stops it."""
    settings = all_fake_settings() + not_ready("renderer", "install ffmpeg")
    brief = build_project(tmp_path, settings=settings)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert "The brief is ready." in result.output


def test_b95_doctor_names_a_tool_that_is_not_ready_with_its_fix(tmp_path: Path) -> None:
    settings = all_fake_settings() + not_ready("speech_synthesizer", "run ollama serve")
    brief = build_project(tmp_path, settings=settings)

    result = runner.invoke(app, ["doctor", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "speech_synthesizer" in result.output
    assert "run ollama serve" in result.output


def test_b95_doctor_names_every_tool_that_is_not_ready(tmp_path: Path) -> None:
    settings = (
        all_fake_settings()
        + not_ready("speech_synthesizer", "run ollama serve")
        + not_ready("renderer", "install ffmpeg")
    )
    brief = build_project(tmp_path, settings=settings)

    result = runner.invoke(app, ["doctor", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "run ollama serve" in result.output
    assert "install ffmpeg" in result.output


def test_b95_doctor_on_a_clean_profile_lists_every_port_as_ready(tmp_path: Path) -> None:
    brief = build_project(tmp_path)

    result = runner.invoke(app, ["doctor", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    for port in ToolPort:
        assert f"{port.value}: ready" in result.output


def test_b95_make_with_a_tool_not_ready_makes_nothing(tmp_path: Path) -> None:
    settings = all_fake_settings() + not_ready("speech_synthesizer", "run ollama serve")
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings)
    video = tmp_path / "videos" / "demo"

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "speech_synthesizer" in result.output
    assert "run ollama serve" in result.output
    assert not (video / "job.json").exists()
    assert not (video / "pictures").exists()
    assert not (video / "voice").exists()
    assert not (video / "report.md").exists()


def test_doctor_with_a_wrong_brief_exits_2(tmp_path: Path) -> None:
    result = runner.invoke(app, ["doctor", str(tmp_path / "videos" / "demo" / "brief.md")])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "brief not found" in result.output


def test_status_lists_built_unstarted_and_broken_videos(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, SHORT_LINE])
    runner.invoke(app, ["make", str(brief)])
    (tmp_path / "videos" / "idle").mkdir()
    broken = tmp_path / "videos" / "zebra"
    broken.mkdir()
    (broken / "job.json").write_text("{not json", encoding="utf-8")

    result = runner.invoke(app, ["status", str(tmp_path)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    demo, idle, zebra = result.output.strip().split("\n\n")
    assert demo.startswith("demo\n")
    assert "done: pictures, voice, motion, render, check, review, report" in demo
    assert "warnings: 1" in demo
    assert idle == "idle\n  not started"
    assert zebra.startswith("zebra\n  broken: the job file")


def test_status_defaults_to_the_current_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner.invoke(app, ["make", str(build_project(tmp_path))])
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["status"])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert result.output.startswith("demo\n")


def test_status_of_an_empty_project_says_so(tmp_path: Path) -> None:
    result = runner.invoke(app, ["status", str(tmp_path)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert "No videos found" in result.output


def test_121_clean_shows_first_deletes_on_request_and_the_next_make_redoes_nothing(
    tmp_path: Path,
) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])
    runner.invoke(app, ["make", str(brief)])
    video = tmp_path / "videos" / "demo"
    assert "its last run was today" in runner.invoke(app, ["clean", str(tmp_path)]).output
    job = json.loads((video / "job.json").read_text(encoding="utf-8"))
    job["started_at"] = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    (video / "job.json").write_text(json.dumps(job), encoding="utf-8")

    shown = runner.invoke(app, ["clean", str(tmp_path)])
    assert shown.exit_code == 0
    assert "Nothing was deleted" in shown.output
    assert (video / "work").is_dir()

    cleaned = runner.invoke(app, ["clean", str(tmp_path), "--delete"])
    assert cleaned.exit_code == 0
    assert "demo:" in cleaned.output
    assert "Freed" in cleaned.output
    assert not (video / "work").exists()

    again = runner.invoke(app, ["make", str(brief)])
    assert again.exit_code == ExitCode.BUILT_CLEAN
    assert [path.name for path in (video / "output").glob("*.mp4")] == ["demo-1.mp4"]
    assert not (video / "work").exists()  # nothing was drawn or checked again


def files_in(folder: Path) -> list[Path]:
    return sorted(path for path in folder.rglob("*") if path.is_file())


def test_script_prints_every_line_and_writes_nothing(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, SHORT_LINE])
    before = files_in(tmp_path)

    result = runner.invoke(app, ["script", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN
    assert result.stdout == f"{GOOD_LINE}\n\n{SHORT_LINE}\n"
    assert files_in(tmp_path) == before


def test_script_keeps_an_error_off_the_normal_output(tmp_path: Path) -> None:
    """`reel script ... | pbcopy` must never copy an error into the clipboard."""
    result = runner.invoke(app, ["script", str(tmp_path / "videos" / "demo" / "brief.md")])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert result.stdout == ""
    assert "brief not found" in result.stderr


# The voice fake says it is not ready: a page with a take must never need it.
TAKE_SETTINGS = (
    all_fake_settings()
    + '\n[adapters.speech_synthesizer.options]\nnot_ready = "never asked"\n'
    + '\n[voice_take]\nfile = "input/voice.mp3"\nquiet_level = 0.012\n'
    + "shortest_break_seconds = 0.6\nlength_tolerance = 0.3\nkept_quiet_seconds = 0.1\n"
)


def test_make_cuts_the_voice_out_of_the_take_and_never_needs_the_voice_tool(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], TAKE_SETTINGS)
    take = '{"total_seconds": 9, "pauses": [{"start": 4, "end": 5}]}'
    (brief.parent / "input" / "voice.mp3").write_text(take, encoding="utf-8")

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output
    assert (brief.parent / "voice" / "scene-2.wav").read_text() == "4.90 to 9.00"


@pytest.mark.parametrize("command", ["make", "doctor"])
def test_a_missing_take_stops_before_anything_is_made(tmp_path: Path, command: str) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], TAKE_SETTINGS)

    result = runner.invoke(app, [command, str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert "voice_take: there is no voice take at" in result.output
    assert not (brief.parent / "pictures").exists()


def test_check_passes_without_a_take_because_the_brief_comes_first(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], TAKE_SETTINGS)

    assert runner.invoke(app, ["check", str(brief)]).exit_code == ExitCode.BUILT_CLEAN


def test_a_take_outside_the_videos_folder_is_a_wrong_profile(tmp_path: Path) -> None:
    settings = TAKE_SETTINGS.replace("input/voice.mp3", "../voice.mp3")
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings)

    result = runner.invoke(app, ["check", str(brief)])

    assert result.exit_code == ExitCode.BRIEF_WRONG
    assert "inside the video's folder" in result.output


def test_b110_make_says_its_progress_on_standard_error_and_standard_output_is_unchanged(
    tmp_path: Path,
) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE])

    result = runner.invoke(app, ["make", str(brief)])

    assert (
        result.stdout
        == "Done: 'Coffee hills'. Read "
        + str(tmp_path / "videos" / "demo" / "report.md")
        + " before posting.\n"
    )
    notification = result.stderr.index("[reelfactory notification]")  # the ending's own block
    lines = result.stderr[:notification].splitlines()
    assert lines
    assert all(re.match(r"\d\d:\d\d:\d\d  \S", line) for line in lines)
    assert [line[10:] for line in lines[:4]] == [
        "validate: started",
        "validate: done",
        "pictures: started",
        "scene 2, option 1: painted (picture 1 of 1)",
    ]
    assert lines[-1].endswith("report: done")


def test_b111_make_pictures_only_paints_and_stops_without_a_take(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], TAKE_SETTINGS)

    result = runner.invoke(app, ["make", str(brief), "--pictures-only"])

    assert result.exit_code == ExitCode.BUILT_CLEAN, result.output
    assert "The pictures are painted" in result.output
    assert "save it as" in result.output  # the take is missing, and the page uses one
    assert (brief.parent / "pictures" / "scene-2-1.png").is_file()
    assert not (brief.parent / "report.md").exists()


def test_b111_make_without_the_option_still_stops_at_a_missing_take(tmp_path: Path) -> None:
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], TAKE_SETTINGS)

    result = runner.invoke(app, ["make", str(brief)])

    assert result.exit_code == ExitCode.STOPPED_BY_ERROR
    assert not (brief.parent / "pictures").exists()
