"""B111: `reel make --pictures-only` paints and stops; its ending says what is next."""

from pathlib import Path

from factory_line import FACTS, FRONT, HOOK_PAINTS, FactoryLine, brief_text_of

from reelfactory.adapters.fakes import FakeProgress
from reelfactory.adapters.fakes.fake_tool import Call
from reelfactory.adapters.fakes.notifier import FakeNotifier
from reelfactory.adapters.fakes.project_files import FakeProjectFiles
from reelfactory.application.brief_reader import read_brief
from reelfactory.application.manager import run_managed
from reelfactory.application.outcome import full_run_ending
from reelfactory.application.pictures_only import PICTURES_ONLY_STATIONS, pictures_only_ending
from reelfactory.domain.errors import TemporaryError
from reelfactory.domain.exit_codes import ExitCode, exit_code_of
from reelfactory.domain.job import Job, Station, StationRecord, WeakResultFlag
from reelfactory.domain.validation import ValidationWarning

ROOT = Path("/project")
FOLDER = ROOT / "videos" / "demo"
BRIEF = FOLDER / "brief.md"
TAKE = FOLDER / "input" / "voice.mp3"
LINE = "One two three."
EFFECT = "- Effect: light @ two\n"
PLACED_EFFECT = "- Effect: steam (540, 900, 160)\n"


def job_with(*scene_fields: str) -> Job:
    """A job whose scene N has the given extra fields, and a painted picture for each scene."""
    text = FRONT
    for number, fields in enumerate(scene_fields, start=1):
        text += f"## Scene {number}\n- Line: {LINE}\n- Picture: A ship\n{fields}\n"
    job = Job(brief=read_brief(text + FACTS))
    for scene in job.brief.scenes:
        job = job.with_record(
            StationRecord(
                scene_number=scene.number,
                station=Station.PICTURES,
                result=f"pictures/scene-{scene.number}-1.png",
            )
        )
    return job


def flag(station: Station, scene_number: int | None = 1) -> WeakResultFlag:
    return WeakResultFlag(scene_number=scene_number, station=station, what="weak")


def with_flag(job: Job, station: Station, scene_number: int | None) -> Job:
    record = job.record_for(scene_number, station)
    if record is None:
        record = StationRecord(scene_number=scene_number, station=station, result="r")
    return job.with_record(record.model_copy(update={"flags": (flag(station, scene_number),)}))


def ended(job: Job, take: Path | None = None, take_exists: bool = False) -> tuple[ExitCode, str]:
    files = FakeProjectFiles(ROOT, {TAKE: b"voice"} if take_exists else None)
    outcome = pictures_only_ending(BRIEF, FOLDER, take, files)(job)
    return outcome.exit_code, outcome.message


def test_b111_the_message_says_where_the_pictures_are_and_ends_with_the_next_command() -> None:
    code, message = ended(job_with(""))

    lines = message.splitlines()
    assert code is ExitCode.BUILT_CLEAN
    assert f"The pictures are painted, in {FOLDER / 'pictures'}." in lines
    assert lines[-1] == f"Then: uv run reel make {BRIEF}"
    assert "First:" not in message  # nothing to do first


def test_b111_an_effect_without_places_names_its_scene_and_picture_file() -> None:
    _, message = ended(job_with("", EFFECT, PLACED_EFFECT))

    assert (
        "- Scene 2: look at pictures/scene-2-1.png and write the places of its effects." in message
    )
    assert "Scene 1" not in message
    assert "Scene 3" not in message
    assert message.splitlines()[-1].startswith("Then: uv run reel make")


def test_b111_the_voice_take_is_named_only_when_the_page_uses_one_and_it_is_missing() -> None:
    _, missing = ended(job_with(""), take=TAKE)
    _, there = ended(job_with(""), take=TAKE, take_exists=True)
    _, no_take_page = ended(job_with(""), take=None)

    assert f"save it as {TAKE}." in missing
    assert f"`uv run reel script {BRIEF}`" in missing
    assert "voice take" not in there
    assert "voice take" not in no_take_page


def test_b111_the_steps_come_in_order_places_then_take_then_make() -> None:
    _, message = ended(job_with(EFFECT), take=TAKE)

    positions = [message.index(text) for text in ("Scene 1:", "voice take", "Then:")]
    assert positions == sorted(positions)


def test_b111_a_flagged_picture_gives_exit_1_and_is_mentioned() -> None:
    code, message = ended(with_flag(job_with(""), Station.PICTURES, 1))

    assert code is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "1 thing to look at" in message
    assert "`uv run reel status`" in message
    assert f"`uv run reel check {BRIEF}`" in message


def test_b111_a_changed_picture_flag_and_warnings_count_too() -> None:
    job = with_flag(job_with(""), Station.CHANGES, 1)
    job = job.model_copy(update={"warnings": (ValidationWarning(check="x", message="m"),)})

    code, message = ended(job)

    assert code is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    assert "2 things to look at" in message


def test_b111_flags_an_older_build_left_do_not_count() -> None:
    job = job_with("")
    for station in (Station.RENDER, Station.CHECK, Station.REVIEW):
        job = with_flag(job, station, None)

    code, message = ended(job)

    assert code is ExitCode.BUILT_CLEAN
    assert "to look at" not in message
    assert (
        exit_code_of(job) is ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT
    )  # a full run still counts them


def test_b111_flags_of_a_scene_no_longer_in_the_brief_do_not_count() -> None:
    job = job_with("").model_copy(update={"brief": read_brief(brief_text_of("x y z.|A ship"))})
    job = job.model_copy(
        update={
            "records": (
                StationRecord(
                    scene_number=9,
                    station=Station.PICTURES,
                    result="r",
                    flags=(flag(Station.PICTURES, 9),),
                ),
            )
        }
    )

    assert ended(job)[0] is ExitCode.BUILT_CLEAN


def picture_questions(factory: FactoryLine) -> list[Call]:
    """The vision model's questions about the painted pictures (not about the video's frames)."""
    folder = factory.video_folder / "pictures"
    return [
        call
        for call in factory.vision.calls
        if isinstance(call.arguments[0], Path) and call.arguments[0].is_relative_to(folder)
    ]


def test_b111_only_validate_pictures_and_changes_run(factory: FactoryLine) -> None:
    factory.write_brief("One two three.|A ship", "Four five.|A sea")
    kept = [station for station in factory.stations() if station.name in PICTURES_ONLY_STATIONS]

    job = factory.run(kept)

    assert [station.name for station in kept] == [
        Station.VALIDATE,
        Station.PICTURES,
        Station.CHANGES,
    ]
    assert factory.synthesizer.calls == []
    assert factory.normalizer.calls == []
    assert factory.renders == []
    assert factory.inspector.calls == []
    assert not (factory.video_folder / "report.md").exists()
    assert {record.station for record in job.records} == {Station.PICTURES}
    assert factory.job_store.load(factory.video_folder) == job  # saved: the full run needs it


def test_b111_the_full_run_afterwards_paints_and_checks_nothing_again(
    factory: FactoryLine,
) -> None:
    factory.write_brief("One two three.|A ship", "Four five.|A sea")
    kept = [station for station in factory.stations() if station.name in PICTURES_ONLY_STATIONS]
    factory.run(kept)
    painted = list(factory.painter.calls)
    asked = picture_questions(factory)
    assert len(painted) == HOOK_PAINTS + 1
    assert asked  # the pictures were checked before the voice take

    factory.run()

    assert factory.painter.calls == painted
    assert picture_questions(factory) == asked  # the Check station asks about frames, not these
    assert factory.changer.calls == []
    assert len(factory.renders) == 1
    assert (factory.video_folder / "report.md").is_file()


def test_b111_the_manager_ends_it_with_the_given_ending_and_notifies_the_same_words(
    factory: FactoryLine,
) -> None:
    factory.write_brief("One two three.|A ship")
    kept = [station for station in factory.stations() if station.name in PICTURES_ONLY_STATIONS]
    notifier = FakeNotifier()
    ending = pictures_only_ending(factory.brief_path, factory.video_folder, None, factory.files)

    outcome = run_managed(
        lambda: factory.run(kept),
        factory.profile.settings.waiting,
        factory.clock,
        notifier,
        factory.files,
        factory.video_folder,
        FakeProgress(),
        ending,
    )

    assert outcome.exit_code in (ExitCode.BUILT_CLEAN, ExitCode.BUILT_WITH_THINGS_TO_LOOK_AT)
    assert outcome.job is not None
    assert outcome.message.startswith("The pictures are painted")
    assert notifier.messages == [outcome.message]
    assert "Read" not in outcome.message  # not the full run's "Read report.md before posting"
    assert full_run_ending(factory.video_folder)(outcome.job).message.startswith("Done:")


def test_b111_a_temporary_error_is_waited_out_as_in_a_full_run(factory: FactoryLine) -> None:
    factory.write_brief("One two three.|A ship", "Four five.|A sea")
    kept = [station for station in factory.stations() if station.name in PICTURES_ONLY_STATIONS]
    factory.painter.fail_next(TemporaryError("busy"))
    ending = pictures_only_ending(factory.brief_path, factory.video_folder, None, factory.files)

    outcome = run_managed(
        lambda: factory.run(kept),
        factory.profile.settings.waiting,
        factory.clock,
        FakeNotifier(),
        factory.files,
        factory.video_folder,
        factory.progress,
        ending,
    )

    assert len(factory.clock.waits) == 1
    assert outcome.message.startswith("The pictures are painted")
