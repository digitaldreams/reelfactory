"""B111 through the wiring, on a copy of the sample page: paint first, build the video later."""

from pathlib import Path

import pytest
from sample_project import GOOD_LINE, all_fake_settings, build_project

from reelfactory.adapters.local_disk import LocalDiskJobStore
from reelfactory.application.outcome import RunOutcome
from reelfactory.domain.errors import ToolNotReadyError
from reelfactory.domain.exit_codes import ExitCode
from reelfactory.domain.job import Station, WeakResultFlag
from reelfactory.wiring import make_video, prepare_run

EFFECTS_LOOK = """
[effects]
night_colour = "#202040"
glow_colour = "#FFCC66"
light_seconds = 1.0
steam_colour = "#FFFFFF"
rain_colour = "#FFFFFF"
landing_height = 100
landing_seconds = 0.3
"""
TAKE_TABLE = (
    '\n[voice_take]\nfile = "input/voice.mp3"\nquiet_level = 0.012\n'
    "shortest_break_seconds = 0.6\nlength_tolerance = 0.3\nkept_quiet_seconds = 0.1\n"
)
# The voice, the finisher and the art reviewer are stopped: this run never needs them.
STOPPED = "".join(
    f'\n[adapters.{port}.options]\nnot_ready = "stopped on purpose"\n'
    for port in ("speech_synthesizer", "video_finisher", "art_reviewer")
)
# The take cutter is not a profile port, so a page with a take and no take file stops a full run.
SETTINGS = all_fake_settings() + EFFECTS_LOOK + TAKE_TABLE + STOPPED


def picture_page(tmp_path: Path, settings: str = SETTINGS) -> Path:
    """Scene 1 a supplied image, scene 2 painted with a light effect that has no places yet."""
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE], settings)
    text = brief.read_text(encoding="utf-8")
    brief.write_text(
        text.replace(
            "- Picture: Hills, view 2\n", "- Picture: Hills, view 2\n- Effect: light @ mist\n"
        ),
        encoding="utf-8",
    )
    return brief


def stations_of(brief: Path) -> list[str]:
    return [station.name for station in prepare_run(brief).only_pictures().stations]


def test_b111_it_keeps_validate_pictures_and_changes_and_asks_only_their_tools(
    tmp_path: Path,
) -> None:
    brief = picture_page(tmp_path)

    kept = prepare_run(brief).only_pictures()

    assert [station.name for station in kept.stations] == [
        Station.VALIDATE,
        Station.PICTURES,
        Station.CHANGES,
    ]
    assert set(kept.tools) == {
        "renderer",
        "image_generator",
        "picture_changer",
        "vision_model",
        "notifier",
    }
    for tool in kept.tools.values():
        tool.check_ready()  # the stopped voice, finisher and reviewer are not among them
    with pytest.raises(ToolNotReadyError):
        prepare_run(brief).tools["video_finisher"].check_ready()


def test_b111_it_works_without_a_take_and_with_a_stopped_voice_finisher_and_reviewer(
    tmp_path: Path,
) -> None:
    brief = picture_page(tmp_path)
    video = brief.parent

    outcome = make_video(brief, pictures_only=True)

    assert outcome.exit_code is ExitCode.BUILT_CLEAN, outcome.message
    assert (video / "pictures" / "scene-2-1.png").is_file()
    assert (video / "job.json").is_file()
    for nothing_made in ("voice", "work", "output", "report.md", "preview.png"):
        assert not (video / nothing_made).exists(), nothing_made
    job = LocalDiskJobStore().load(video)
    assert job is not None
    assert {record.station for record in job.records} == {Station.PICTURES}


def test_b111_the_message_with_a_missing_take_and_an_effect_without_places(
    tmp_path: Path,
) -> None:
    brief = picture_page(tmp_path)
    video = brief.parent

    outcome = make_video(brief, pictures_only=True)

    assert outcome.message == (
        f"The pictures are painted, in {video / 'pictures'}.\n"
        "No voice, report or video was made.\n"
        "First:\n"
        "- Scene 2: look at pictures/scene-2-1.png and write the places of its effects.\n"
        f"- Make the voice take from the text of `uv run reel script {brief}` "
        f"and save it as {video / 'input' / 'voice.mp3'}.\n"
        f"Then: uv run reel make {brief}"
    )


def test_b111_the_full_run_afterwards_paints_and_checks_nothing_again(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = all_fake_settings() + EFFECTS_LOOK
    brief = picture_page(tmp_path, settings)
    video = brief.parent
    assert make_video(brief, pictures_only=True).job is not None
    capsys.readouterr()
    before = (video / "pictures" / "scene-2-1.png").read_bytes()

    outcome = make_video(brief)

    said = capsys.readouterr().err
    assert outcome.message.startswith("Done:"), outcome.message
    assert "painted (" not in said
    assert "checking" not in said
    assert (video / "pictures" / "scene-2-1.png").read_bytes() == before
    assert (video / "report.md").is_file()


def test_b111_a_painter_that_is_not_ready_stops_it_before_any_work(tmp_path: Path) -> None:
    settings = SETTINGS + '\n[adapters.image_generator.options]\nnot_ready = "start the painter"\n'
    brief = picture_page(tmp_path, settings)

    outcome = make_video(brief, pictures_only=True)

    assert outcome.exit_code is ExitCode.STOPPED_BY_ERROR
    assert "image_generator" in outcome.message
    assert "start the painter" in outcome.message
    assert not (brief.parent / "job.json").exists()
    assert not (brief.parent / "pictures").exists()


def test_b111_a_wrong_brief_still_exits_2(tmp_path: Path) -> None:
    brief = picture_page(tmp_path)
    brief.write_text(brief.read_text(encoding="utf-8").replace('id = "demo"', 'id = "x"'))

    outcome = make_video(brief, pictures_only=True)

    assert outcome.exit_code is ExitCode.BRIEF_WRONG
    assert "the brief's id is 'x'" in outcome.message


def built_before(tmp_path: Path) -> tuple[Path, RunOutcome]:
    """A page built by a full run, then given a flag a later Review would have left."""
    brief = picture_page(tmp_path, all_fake_settings() + EFFECTS_LOOK)
    first = make_video(brief)
    assert first.job is not None
    store = LocalDiskJobStore()
    job = store.load(brief.parent)
    assert job is not None
    review = job.record_for(None, Station.REVIEW)
    assert review is not None
    flag = WeakResultFlag(station=Station.REVIEW, what="an old advice")
    store.save(brief.parent, job.with_record(review.model_copy(update={"flags": (flag,)})))
    return brief, first


def test_b111_on_a_video_built_before_a_changed_picture_is_painted_and_the_rest_is_left(
    tmp_path: Path,
) -> None:
    brief, _ = built_before(tmp_path)
    video = brief.parent
    old_pictures = (video / "pictures" / "scene-2-1.png").read_bytes()
    report = (video / "report.md").read_bytes()
    outputs = {path: path.read_bytes() for path in (video / "output").iterdir()}
    assert outputs
    brief.write_text(
        brief.read_text(encoding="utf-8").replace("Hills, view 2", "Another hill"),
        encoding="utf-8",
    )

    outcome = make_video(brief, pictures_only=True)

    assert (video / "pictures" / "scene-2-1.png").read_bytes() != old_pictures
    assert (video / "report.md").read_bytes() == report
    assert {path: path.read_bytes() for path in (video / "output").iterdir()} == outputs
    assert outcome.message.startswith("The pictures are painted")


def test_b111_an_old_review_flag_does_not_change_the_exit_code(tmp_path: Path) -> None:
    brief, _ = built_before(tmp_path)
    brief.write_text(  # the effect now has places, so nothing is left to look at
        brief.read_text(encoding="utf-8").replace(
            "- Effect: light @ mist", "- Effect: light (300, 500) @ mist"
        ),
        encoding="utf-8",
    )

    outcome = make_video(brief, pictures_only=True)

    assert outcome.job is not None
    assert outcome.job.flags  # the old flag is still in the job
    assert outcome.exit_code is ExitCode.BUILT_CLEAN, outcome.message
    assert "to look at" not in outcome.message


def test_b111_the_real_workflow_paint_then_edit_the_brief_then_one_full_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Between the two runs the owner's agent writes the places, a Sound and a Camera line, and the
    take arrives. None of that may paint, change or check a picture again."""
    settings = all_fake_settings() + EFFECTS_LOOK + TAKE_TABLE
    brief = build_project(tmp_path, [GOOD_LINE, GOOD_LINE, GOOD_LINE], settings)
    video = brief.parent
    text = brief.read_text(encoding="utf-8")
    text = text.replace(
        "- Picture: Hills, view 2\n",
        "- Picture: Hills, view 2\n- Effect: light @ mist\n",
    ).replace(
        "- Picture: Hills, view 3\n",
        "- Picture: Hills, view 3\n- Change: Hills with a little more mist @ mist\n",
    )
    brief.write_text(text, encoding="utf-8")
    painting = make_video(brief, pictures_only=True)
    assert painting.job is not None, painting.message
    assert "voice take" in painting.message  # the take is still to come
    pictures = {path: path.read_bytes() for path in (video / "pictures").iterdir()}
    assert len(pictures) > 2  # scene 2 and the first picture and the change of scene 3
    capsys.readouterr()

    brief.write_text(
        text.replace(
            "- Effect: light @ mist", "- Effect: light (300, 500) @ mist\n- Camera: slow push in"
        ).replace("- Picture: Hills, view 3\n", "- Picture: Hills, view 3\n- Sound: leaves\n"),
        encoding="utf-8",
    )
    (video / "sounds").mkdir()
    (video / "sounds" / "leaves.wav").write_bytes(b"leaves")
    (video / "input" / "voice.mp3").write_text(
        '{"total_seconds": 9, "pauses": [{"start": 3, "end": 4}, {"start": 6, "end": 7}]}',
        encoding="utf-8",
    )

    built = make_video(brief)

    said = capsys.readouterr().err
    assert built.exit_code in (ExitCode.BUILT_CLEAN, ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT), (
        built.message
    )
    assert built.message.startswith("Done:")
    assert "painted" not in said
    assert "checking" not in said
    assert {path: path.read_bytes() for path in (video / "pictures").iterdir()} == pictures
    assert (video / "report.md").is_file()
    assert list((video / "output").glob("*.mp4"))
