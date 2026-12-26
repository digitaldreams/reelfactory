"""B113 through the wiring: no voice take yet, so the page's own voice speaks, after a warning."""

import json
from pathlib import Path

import pytest
from sample_project import GOOD_LINE, all_fake_settings, build_project

from reelfactory.domain.exit_codes import ExitCode
from reelfactory.wiring import check_tools, make_video

TAKE_TABLE = (
    '\n[voice_take]\nfile = "input/voice.mp3"\nquiet_level = 0.012\n'
    "shortest_break_seconds = 0.6\nlength_tolerance = 0.3\nkept_quiet_seconds = 0.1\n"
)
SPEAK = TAKE_TABLE + 'when_missing = "speak"\n'
STOPPED_VOICE = '\n[adapters.speech_synthesizer.options]\nnot_ready = "start the voice"\n'
TAKE = '{"total_seconds": 9, "pauses": [{"start": 4, "end": 5}]}'
FROM_THE_TAKE = "4.90 to 9.00"


def page(tmp_path: Path, settings: str) -> Path:
    return build_project(tmp_path, [GOOD_LINE, GOOD_LINE], all_fake_settings() + settings)


def add_take(brief: Path) -> None:
    (brief.parent / "input" / "voice.mp3").write_text(TAKE, encoding="utf-8")


def second_line(brief: Path) -> bytes:
    return (brief.parent / "voice" / "scene-2.wav").read_bytes()


def test_b113_without_a_take_the_run_warns_and_the_pages_voice_speaks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = page(tmp_path, SPEAK)

    outcome = make_video(brief)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN, outcome.message
    take = brief.parent / "input" / "voice.mp3"
    warning = f"WARNING: there is no voice take at {take}, so 'fake' speaks the lines"
    assert capsys.readouterr().err.count(warning) == 1
    assert second_line(brief)


def test_b113_a_take_that_is_there_always_wins_and_the_voice_is_not_even_asked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = page(tmp_path, SPEAK + STOPPED_VOICE)
    add_take(brief)

    outcome = make_video(brief)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN, outcome.message
    assert second_line(brief).decode() == FROM_THE_TAKE
    assert "WARNING" not in capsys.readouterr().err


def test_b113_a_take_added_after_a_draft_replaces_the_voice_and_paints_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    brief = page(tmp_path, SPEAK)
    make_video(brief)
    assert second_line(brief) != FROM_THE_TAKE.encode()
    capsys.readouterr()
    add_take(brief)

    outcome = make_video(brief)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN, outcome.message
    assert second_line(brief).decode() == FROM_THE_TAKE
    assert "painted (" not in capsys.readouterr().err


def test_b113_the_spoken_lines_are_kept_by_the_next_run(tmp_path: Path) -> None:
    brief = page(tmp_path, SPEAK)
    make_video(brief)
    voice = brief.parent / "voice" / "scene-2.wav"
    made_at = voice.stat().st_mtime_ns

    make_video(brief)

    assert voice.stat().st_mtime_ns == made_at


def test_b113_a_stopped_voice_stops_the_run_because_it_is_needed_now(tmp_path: Path) -> None:
    brief = page(tmp_path, SPEAK + STOPPED_VOICE)

    for outcome in (make_video(brief), check_tools(brief)):
        assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
        assert "start the voice" in outcome.message


def test_b113_painting_only_does_not_warn_because_nothing_is_spoken(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    make_video(page(tmp_path, SPEAK), pictures_only=True)

    assert "WARNING" not in capsys.readouterr().err


def test_b113_stop_is_the_default(tmp_path: Path) -> None:
    outcome = make_video(page(tmp_path, TAKE_TABLE))

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "there is no voice take at" in outcome.message


def test_b113_the_new_setting_does_not_cut_an_old_take_again(tmp_path: Path) -> None:
    """The settings are part of what a cut line is made from; this one must stay out."""
    brief = page(tmp_path, TAKE_TABLE)
    add_take(brief)
    make_video(brief)
    job = json.loads((brief.parent / "job.json").read_text(encoding="utf-8"))
    recorded = [r["made_from"]["voice_take"] for r in job["records"] if r["station"] == "voice"]

    assert recorded
    assert all("when_missing" not in text for text in recorded)
