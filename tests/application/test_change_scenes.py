"""Tests for a scene that changes in steps: its brief, the Changes station, its timeline (134)."""

import pytest
from factory_line import FACTS, FRONT, SAMPLE, FactoryLine

from reelfactory.adapters.fakes import FakePictureChanger, FakeRenderer, FakeVisionModel
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.changes import ChangesStation
from reelfactory.application.check import moving_until, planned_changes
from reelfactory.application.profile_loader import load_profile
from reelfactory.application.render import RenderStation
from reelfactory.application.validate import run_validate
from reelfactory.domain.brief import TimedItem
from reelfactory.domain.errors import BriefWrongError, ProfileWrongError, UnknownError
from reelfactory.domain.job import Job, PictureDescription, Station, StationRecord
from reelfactory.domain.profile import PICTURE_CHANGE_FILE, PROFILE_FILES, Profile
from reelfactory.domain.timeline import Timeline, TimelineEntry

# The fake aligner gives every spoken word 0.4 s: "sink" starts at 0.8, "clear" at 2.0.
LINE = "The grounds sink and soon clear coffee is left."
SINK = "- Change: The grounds lie at the bottom @ sink\n"
CLEAR = "- Change: The coffee is clear @ clear\n"
RED = (200, 30, 30)


def job_of(fields: str, picture: str = "A bowl of cloudy coffee") -> Job:
    scene = f"## Scene 1\n- Line: {LINE}\n- Picture: {picture}\n{fields}"
    return Job(brief=read_brief(FRONT + scene + FACTS))


def sample_texts() -> dict[str, str]:
    return {path: (SAMPLE / path).read_text() for path in PROFILE_FILES}


def page_without_a_changer() -> Profile:
    texts = sample_texts()
    table = '[adapters.picture_changer]\nuse = "fake"\n'
    assert table in texts["settings.toml"]
    texts["settings.toml"] = texts["settings.toml"].replace(table, "")
    return load_profile("sample", texts)


def name_of(change: int, option: int) -> str:
    return f"pictures/scene-1-change-{change}-{option}.png"


def show_change(factory: FactoryLine, *names: str) -> None:
    """Let the code check see a change in these pictures."""
    for name in names:
        factory.picture_inspector.paint_top(factory.video_folder / name, RED)


def changed(factory: FactoryLine, job: Job) -> tuple[Job, StationRecord]:
    """Run Pictures and Changes; the job and the scene's Changes record."""
    job = factory.changes.run(factory.pictures.run(job))
    record = job.record_for(1, Station.CHANGES)
    assert record is not None
    return job, record


def problems_of(factory: FactoryLine, fields: str, profile: Profile | None = None) -> str:
    brief = job_of(fields).brief.model_copy(update={"id": factory.video_folder.name})
    with pytest.raises(BriefWrongError) as caught:
        run_validate(
            brief,
            profile or factory.profile,
            factory.video_folder,
            factory.files,
            FakeRenderer(),
        )
    return "\n".join(caught.value.problems)


# --- the brief ---


def test_a_change_is_read_with_its_cue() -> None:
    (scene,) = job_of(SINK + "- Change: It is clear @ 2s\n").brief.scenes

    assert scene.changes == (
        TimedItem(text="The grounds lie at the bottom", cue_word="sink"),
        TimedItem(text="It is clear", cue_seconds=2),
    )


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ("- Camera: slow push in\n" + SINK, "a scene with a Change has no camera move"),
        ("- Change: It is clear\n", "the change 'It is clear' needs a cue"),
        (CLEAR + SINK, "must be cued later than the change 'The coffee is clear'"),
        (SINK + "- Change: It is clear @ 2s\n", "all be cued by words or all by seconds"),
        ("- Motion: mist\n" + SINK, "a Change or a line with Motion, not both"),
        ("- Effect: steam (5, 5, 5)\n" + SINK, "a Change or a line with Effect, not both"),
        (
            "- Traveller: input/cup.png\n- Stop: A (1, 2) @ sink\n- Stop: B (3, 4) @ clear\n"
            + SINK,
            "a Change or a line with Traveller, not both",
        ),
    ],
)
def test_validate_refuses_a_change_that_cannot_be_made(
    factory: FactoryLine, fields: str, message: str
) -> None:
    assert message in problems_of(factory, fields)


def test_a_page_without_a_picture_changer_refuses_a_change(factory: FactoryLine) -> None:
    problems = problems_of(factory, SINK, page_without_a_changer())

    assert "no [adapters.picture_changer]" in problems


def test_two_good_changes_pass(factory: FactoryLine) -> None:
    brief = job_of(SINK + CLEAR).brief.model_copy(update={"id": factory.video_folder.name})

    run_validate(brief, factory.profile, factory.video_folder, factory.files, FakeRenderer())


def test_the_prompt_must_say_where_the_change_goes() -> None:
    texts = sample_texts() | {PICTURE_CHANGE_FILE: "Change it."}

    with pytest.raises(ProfileWrongError, match=r"write \{change\} where"):
        load_profile("sample", texts)


# --- the station ---


def test_each_change_is_painted_into_the_first_picture_with_the_pages_words(
    factory: FactoryLine,
) -> None:
    show_change(factory, name_of(1, 1), name_of(2, 1))

    _, record = changed(factory, job_of(SINK + CLEAR))

    first_picture = factory.video_folder / "pictures/scene-1-1.png"
    assert [call.arguments[0] for call in factory.changer.calls] == [first_picture] * 2
    request = factory.changer.calls[0].arguments[1]
    assert isinstance(request, str)
    assert request.startswith("The grounds lie at the bottom. Keep everything else")
    assert record.changed_pictures == (name_of(1, 1), name_of(2, 1))
    assert record.flags == ()
    assert {o.from_description for o in record.picture_options} == {PictureDescription.CHANGE}


def test_the_vision_model_is_asked_about_the_change(factory: FactoryLine) -> None:
    show_change(factory, name_of(1, 1))

    changed(factory, job_of(SINK))

    questions = factory.vision.calls[-1].arguments[1]
    assert questions == ('Is this true of the picture: "The grounds lie at the bottom"?',)


def test_a_change_nobody_can_see_is_painted_again_without_asking_the_model(
    factory: FactoryLine,
) -> None:
    show_change(factory, name_of(1, 2))

    _, record = changed(factory, job_of(SINK))

    assert record.changed_pictures == (name_of(1, 2),)
    assert len(factory.changer.calls) == 2
    asked = [call.arguments[0] for call in factory.vision.calls]
    assert factory.video_folder / name_of(1, 1) not in asked


def test_another_picture_is_not_a_change_and_the_closest_is_flagged(factory: FactoryLine) -> None:
    for option in range(1, factory.profile.settings.pictures.options + 1):
        factory.picture_inspector.paint_flat(factory.video_folder / name_of(1, option), RED)

    job, record = changed(factory, job_of(SINK))

    assert record.changed_pictures == (name_of(1, 1),)
    (flag,) = record.flags
    assert flag.what.endswith("no option passed; the closest one was used")
    assert flag.reasons == ("missed: Is it still the same picture around the change?",)
    assert job.flags == (flag,)


def test_a_checker_without_an_answer_is_told_apart_from_a_no(factory: FactoryLine) -> None:
    for option in range(1, factory.profile.settings.pictures.options + 1):
        show_change(factory, name_of(1, option))
        factory.vision.no_answer_for(factory.video_folder / name_of(1, option))

    _, record = changed(factory, job_of(SINK))

    (reason,) = record.flags[0].reasons
    assert reason.startswith("could not answer: ")


def test_b24_all_painting_comes_before_the_release_and_all_checking_in_a_round(
    factory: FactoryLine,
) -> None:
    show_change(factory, name_of(1, 1), name_of(2, 1))
    job = factory.pictures.run(job_of(SINK + CLEAR))
    calls: list[Call] = []
    station = ChangesStation(
        FakePictureChanger(shared_calls=calls),
        FakeVisionModel(shared_calls=calls),
        factory.picture_inspector,
        factory.profile,
        factory.video_folder,
        factory.files,
        factory.progress,
    )

    station.run(job)

    assert [call.method for call in calls] == [
        "change",
        "change",
        "release",
        *["answer_yes_no"] * 2,
    ]


def test_b24_a_round_with_nothing_to_check_does_not_release_the_changer(
    factory: FactoryLine,
) -> None:
    job = factory.pictures.run(job_of(SINK))
    for option in range(1, factory.profile.settings.pictures.options + 1):
        factory.changer.make_nothing_for(factory.video_folder / name_of(1, option))

    factory.changes.run(job)

    assert factory.changer.release_count == 0


def test_b24_the_changer_is_released_before_the_checks_of_each_round(
    factory: FactoryLine,
) -> None:
    """Every round: change, release of the changer, then the checks; the checker is not released."""
    rounds = factory.profile.settings.pictures.options
    question = 'Is this true of the picture: "The grounds lie at the bottom"?'
    options = range(1, rounds + 1)
    for option in options:
        show_change(factory, name_of(1, option))  # every round reaches the vision model
    job = factory.pictures.run(job_of(SINK))
    calls: list[Call] = []
    changer = FakePictureChanger(shared_calls=calls)
    checker = FakeVisionModel(shared_calls=calls)
    for option in options:
        checker.say_no_to(factory.video_folder / name_of(1, option), question)
    station = ChangesStation(
        changer,
        checker,
        factory.picture_inspector,
        factory.profile,
        factory.video_folder,
        factory.files,
        factory.progress,
    )

    station.run(job)

    assert [call.method for call in calls] == ["change", "release", "answer_yes_no"] * rounds
    assert [call.arguments for call in calls if call.method == "release"] == [
        ("FakePictureChanger",)
    ] * rounds
    assert changer.release_count == rounds
    assert checker.release_count == 0


def test_a_second_run_paints_nothing_and_keeps_the_record(factory: FactoryLine) -> None:
    show_change(factory, name_of(1, 1))
    first, _ = changed(factory, job_of(SINK))

    second = factory.changes.run(first)

    assert len(factory.changer.calls) == 1
    assert second == first


def test_a_run_that_was_stopped_keeps_the_finished_pictures(factory: FactoryLine) -> None:
    show_change(factory, name_of(1, 1))
    job = factory.pictures.run(job_of(SINK))
    factory.changes.run(job)

    factory.changes.run(job)  # the same job without the record

    assert len(factory.changer.calls) == 1


@pytest.mark.parametrize(
    "again", [job_of(CLEAR), job_of(SINK, picture="Another bowl")], ids=["change", "picture"]
)
def test_other_words_or_another_first_picture_paint_the_change_again(
    factory: FactoryLine, again: Job
) -> None:
    show_change(factory, name_of(1, 1))
    first, _ = changed(factory, job_of(SINK))

    changed(factory, again.model_copy(update={"records": first.records}))

    assert len(factory.changer.calls) == 2


def test_a_change_that_cannot_be_made_keeps_the_picture_before_it_and_is_tried_again(
    factory: FactoryLine,
) -> None:
    show_change(factory, name_of(1, 1), name_of(2, 1))
    options = range(1, factory.profile.settings.pictures.options + 1)
    broken = [factory.video_folder / name_of(2, option) for option in options]
    for path in broken:
        factory.changer.make_nothing_for(path)

    job, record = changed(factory, job_of(SINK + CLEAR))

    assert record.changed_pictures == (name_of(1, 1), name_of(1, 1))
    assert record.flags[0].what.endswith("could not be painted; the picture before it stays")
    calls = len(factory.changer.calls)
    factory.changes.run(job)
    assert len(factory.changer.calls) == calls + len(broken)


def test_removing_the_change_line_drops_the_record(factory: FactoryLine) -> None:
    first, _ = changed(factory, job_of(SINK))

    without = factory.changes.run(job_of("").model_copy(update={"records": first.records}))

    assert without.record_for(1, Station.CHANGES) is None


def test_changes_before_the_pictures_is_an_unknown_error(factory: FactoryLine) -> None:
    with pytest.raises(UnknownError, match="changes ran before the picture"):
        factory.changes.run(job_of(SINK))


# --- the timeline ---


def built_entry(factory: FactoryLine, fields: str) -> TimelineEntry:
    show_change(factory, name_of(1, 1), name_of(2, 1))
    station = RenderStation(
        factory.renderer, factory.finisher, factory.profile, factory.video_folder, factory.files
    )
    station.run(factory.made_before_motion(job_of(fields)))
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)
    return timeline.entries[0]


def test_each_picture_shows_from_its_word_and_the_camera_holds_still(factory: FactoryLine) -> None:
    entry = built_entry(factory, SINK + CLEAR)

    folder = factory.video_folder
    assert [change.start for change in entry.changes] == pytest.approx([0.8, 2.0])
    assert entry.picture_at(0.79) == folder / "pictures/scene-1-1.png"
    assert entry.picture_at(0.81) == folder / name_of(1, 1)
    assert entry.picture_at(3) == folder / name_of(2, 1)
    assert entry.camera.is_still
    assert moving_until(entry) == entry.start
    assert sum(entry.held_seconds) == pytest.approx(entry.length)


def test_a_change_moved_to_another_word_renders_again_but_paints_nothing(
    factory: FactoryLine,
) -> None:
    show_change(factory, name_of(1, 1))
    job = factory.render.run(factory.made_before_motion(job_of(SINK)))
    later = job_of(SINK.replace("@ sink", "@ clear")).model_copy(update={"records": job.records})

    factory.render.run(factory.made_before_motion(later))

    assert len(factory.changer.calls) == 1
    assert len(factory.renders) == 2


def test_the_cut_to_a_changed_picture_is_planned(factory: FactoryLine) -> None:
    built_entry(factory, SINK)
    timeline = factory.renderer.calls[-1].arguments[0]
    assert isinstance(timeline, Timeline)

    assert any(second == pytest.approx(0.8) for second in planned_changes(timeline))


def test_b110_changes_say_each_picture_and_the_round_of_checking(factory: FactoryLine) -> None:
    show_change(factory, name_of(1, 1), name_of(2, 1))
    job = factory.pictures.run(job_of(SINK + CLEAR))
    factory.progress.lines.clear()

    factory.changes.run(job)

    assert factory.progress.lines == [
        "scene 1, change 1, option 1: painted (picture 1 of 2)",
        "scene 1, change 2, option 1: painted (picture 2 of 2)",
        "checking 2 pictures",
    ]


def test_b110_a_change_kept_from_an_earlier_run_says_kept(factory: FactoryLine) -> None:
    show_change(factory, name_of(1, 1))
    job = factory.pictures.run(job_of(SINK))
    factory.changes.run(job)
    factory.progress.lines.clear()

    factory.changes.run(job)  # the job has no Changes record yet: the kept picture is reused

    assert factory.progress.lines == [
        "scene 1, change 1, option 1: kept from an earlier run (picture 1 of 1)",
        "checking 1 picture",
    ]


def test_b110_a_change_the_tool_could_not_make_says_so(factory: FactoryLine) -> None:
    factory.changer.make_nothing_for(factory.video_folder / name_of(1, 1))
    show_change(factory, name_of(1, 2))
    job = factory.pictures.run(job_of(SINK))
    factory.progress.lines.clear()

    factory.changes.run(job)

    assert factory.progress.lines[:2] == [
        "scene 1, change 1, option 1: not made (picture 1 of 1)",
        "scene 1, change 1, option 2: painted (picture 1 of 1)",
    ]
